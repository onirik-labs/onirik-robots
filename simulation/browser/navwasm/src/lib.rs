//! nav-rs in the browser simulator. The page (docs/src/scripts/sim/nav.js) owns the physics and the lidar; this
//! crate owns the map and the navigation, the `bring_your_own_loop` way:
//!
//! - every scan: [`Mapper::integrate`] builds the log-odds map from 2D range scans;
//! - every 50 ms tick: a costmap crop round the base, the controller ([`LegFollower`](nav_rs::follow_legs::LegFollower)), the
//!   guard on every twist, and a replan when the kept path is blocked;
//! - paths come from [`SpinAStar`]: straight legs with a turn on the spot between them, a part turn where a whole one has no room;
//! - goals come from a click (a place, and a heading or none) or from nav-rs's [`Explorer`], goal after goal until nothing is left to see.
//!
//! The ABI is plain `extern "C"` on numbers and pointers into this module's memory, so the build
//! needs only `cargo build --target wasm32-unknown-unknown`: no wasm-bindgen, no JS glue generator.
//! One navigator per page, kept in a thread-local (the browser runs this on one thread).

use std::cell::RefCell;

use nav_rs::cells::GRID_UNKNOWN;
use nav_rs::controller::{ControlInput, Controller, ControllerSpec, LocalController};
use nav_rs::costmap::{CostParams, UnknownPolicy, costmap, crop_costmap};
use nav_rs::explore::{End, Explorer, ExplorerParams, FRONTIER_REACH_M, FloorCell, Frontiers, Known, OCCUPIED_CELL, Sight, Step, is_free};
use nav_rs::follow::{DiffDriveBase, DiffTwist, FollowParams, Limits};
use nav_rs::footprint::Footprint;
use nav_rs::guard::{Aimed, GuardParams, Verdict, guard_aimed};
use nav_rs::mapping::{Mapper, MapperParams, RangeScan};
use nav_rs::planner::{PlanError, PlanOpts, Planner, SpinAStar, first_blocked};
use nav_rs::{Grid, Pose2};

/// Onirik v0 as built (rev K6.1, oniri's generated model) round its drive axle, which sits 140 mm
/// behind the frame's front: rear end caps 466 mm behind, the camera 212 mm ahead, the tyres' outer
/// faces 292 mm out. Padded like nav-rs's reference box (half a 5 cm cell's diagonal).
pub const PAD_M: f64 = 0.035;
pub const V0_BOX_M: [f64; 4] = [-0.466, 0.212, -0.292, 0.292];

pub fn v0_footprint() -> Footprint {
    Footprint::Rect {
        x_min_m: V0_BOX_M[0] - PAD_M,
        x_max_m: V0_BOX_M[1] + PAD_M,
        y_min_m: V0_BOX_M[2] - PAD_M,
        y_max_m: V0_BOX_M[3] + PAD_M,
    }
}

/// Side of the crop round the base the controller and guard read, cells (5 m at 5 cm).
const CROP_CELLS: usize = 100;
/// A fresh crop every this many ticks; the kept path checked against it every this many.
const CROP_EVERY: u64 = 2;
const CHECK_EVERY: u64 = 10;
/// The base is known to stand on free floor: this disc round the start is free before any scan.
const START_FREE_M: f64 = 0.8;
const FREE_SEED: i8 = -40;
/// A gap this wide between cells of seen floor is one no ray has met, m.
const SPECK_M: f64 = 0.10;
/// While it drives to a goal the explorer looks this often, ticks, whether the edge it goes to see has been seen from afar.
const LOOK_EVERY: u64 = 20;
/// One exploration ends after this long, s, and this far, m: no more than a stop for a run gone wrong.
const EXPLORE_MAX_S: f64 = 3600.0;
const EXPLORE_MAX_M: f64 = 2000.0;
/// A goal is given up when it takes this long, s, on top of twice the time that its longest path takes at full speed.
const GOAL_SPARE_S: f64 = 60.0;
/// A tick, for the explorer's clock.
const TICK_NS: u64 = 50_000_000;
/// Guard stops in a row before the path is planned again.
const STOPS_REPLAN: u32 = 20;

/// What the navigator is doing, as the page shows it.
#[repr(i32)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Status {
    Idle = 0,
    Driving = 1,
    Arrived = 2,
    NoPath = 3,
    ExploreDone = 4,
    Blocked = 5,
}

pub struct Nav {
    mapper: Mapper,
    fp: Footprint,
    base: DiffDriveBase,
    cost_params: CostParams,
    guard_params: GuardParams,
    planner: SpinAStar,
    controller: LocalController,
    crop: Option<Grid<u8>>,
    crop_age_ms: u64,
    path: Vec<(f64, f64)>,
    goal: Option<Pose2>,
    explorer: Option<Explorer<Frontiers>>,
    goal_ticks: u64,
    goal_ticks_max: u64,
    stops: u32,
    ticks: u64,
    pub status: Status,
    pub cmd: DiffTwist,
    pub verdict: i32,
}

impl Nav {
    /// A map window and the base's speed limits. The map starts unknown except a disc round
    /// `start`, where the base stands.
    pub fn new(
        origin: (f64, f64),
        res: f64,
        size: (usize, usize),
        start: Pose2,
        v_max: f64,
        w_max: f64,
    ) -> Result<Self, String> {
        let mut grid = Grid::new(origin.0, origin.1, res, size.0, size.1, GRID_UNKNOWN);
        let n = (START_FREE_M / res).ceil() as i64;
        if let Some((cx, cy)) = grid.cell_of(start.x_m, start.y_m) {
            for dy in -n..=n {
                for dx in -n..=n {
                    let (ix, iy) = (cx as i64 + dx, cy as i64 + dy);
                    if ix < 0 || iy < 0 || ix as usize >= size.0 || iy as usize >= size.1 {
                        continue;
                    }
                    if ((dx * dx + dy * dy) as f64).sqrt() * res <= START_FREE_M {
                        grid.data[iy as usize * size.0 + ix as usize] = FREE_SEED;
                    }
                }
            }
        }
        let mapper = Mapper::from_grid(grid, MapperParams::default())?;
        let fp = v0_footprint();
        let limits = Limits {
            v_max,
            w_max,
            a_lin: 0.8,
            a_ang: 2.5,
        };
        let follow = FollowParams {
            xy_tol_m: 0.10,
            ..FollowParams::default()
        };
        // Plan through floor no scan has seen too, at nav-rs's unknown cost (60 of 252), so seen
        // floor is preferred: a click on unseen floor sends the robot that way, and the path is planned
        // again when the scans show something on it. Planning only through seen floor refused most
        // clicks in the scanned office (14 of 18, 2026-12-18), where the lidar sees little past the
        // chairs. The guard lets unknown cells by as well: the robot's own frame hides most of what
        // is behind it (sim: 82 % of the rear quadrant), and a guard that forbade unknown would never
        // let it turn round.
        let cost_params = CostParams {
            footprint: fp,
            unknown_policy: UnknownPolicy::Traverse,
            ..CostParams::default()
        };
        let guard_params = GuardParams {
            footprint: fp,
            unknown_policy: UnknownPolicy::Traverse,
            ..GuardParams::default()
        };
        // A goal too near something moves to the nearest spot where the base fits, up to half a
        // metre (nav-rs's default is 0.25 m): a click beside a desk sends the robot beside it.
        let opts = PlanOpts {
            footprint: fp,
            goal_tolerance_m: 0.5,
            max_expansions: 16 * size.0 * size.1, // every cell at every heading
            ..PlanOpts::default()
        };
        Ok(Self {
            mapper,
            fp,
            base: DiffDriveBase { limits },
            cost_params,
            guard_params,
            planner: SpinAStar::new(opts, limits).guarded_by(&guard_params, &follow),
            controller: LocalController::new(ControllerSpec::Legs(follow)),
            crop: None,
            crop_age_ms: 0,
            path: Vec::new(),
            goal: None,
            explorer: None,
            goal_ticks: 0,
            goal_ticks_max: 0,
            stops: 0,
            ticks: 0,
            status: Status::Idle,
            cmd: DiffTwist::ZERO,
            verdict: 0,
        })
    }

    pub fn map(&self) -> &Grid<i8> {
        self.mapper.map()
    }

    pub fn path(&self) -> &[(f64, f64)] {
        &self.path
    }

    pub fn goal(&self) -> Option<Pose2> {
        self.goal
    }

    pub fn exploring(&self) -> bool {
        self.explorer.is_some()
    }

    /// One 2D scan from `sensor` (its pose in the map frame). Cells newly seen.
    pub fn integrate(&mut self, sensor: Pose2, scan: &RangeScan) -> usize {
        self.mapper.integrate(sensor, scan)
    }

    /// A way to `goal`, kept as the path. A replan (`again`) goes on with the goal's time.
    fn plan_to(&mut self, from: Pose2, goal: Pose2, again: bool) -> Result<(), PlanError> {
        let cost = costmap(self.mapper.map(), &self.cost_params);
        let path = self.planner.plan(&cost, from, goal)?;
        self.set_out(goal, path, again);
        Ok(())
    }

    fn set_out(&mut self, goal: Pose2, path: Vec<(f64, f64)>, again: bool) {
        let metres: f64 = path.windows(2).map(|w| (w[1].0 - w[0].0).hypot(w[1].1 - w[0].1)).sum();
        let ticks = ((GOAL_SPARE_S + 2.0 * metres / self.base.limits.v_max) * 1e9) as u64 / TICK_NS;
        self.path = path;
        self.goal = Some(goal);
        self.controller.new_path();
        self.stops = 0;
        if again {
            self.goal_ticks_max = self.goal_ticks_max.max(ticks);
        } else {
            (self.goal_ticks, self.goal_ticks_max) = (0, ticks);
        }
        self.status = Status::Driving;
    }

    /// Drive to `goal` from `from`. When no plan reaches it, the planner's reason (and status
    /// `NoPath`): the goal too near an obstacle, no way there, no room to turn, off the map.
    /// A NaN heading: any will do, and the base ends facing the way it came.
    pub fn set_goal(&mut self, from: Pose2, goal: Pose2) -> Result<(), PlanError> {
        self.explorer = None;
        let planned = self.plan_to(from, goal, false);
        if planned.is_err() {
            self.stop(Status::NoPath);
        }
        planned
    }

    /// Explore: goal after goal until nothing is left to see. False when there is none from here.
    pub fn explore(&mut self, from: Pose2) -> bool {
        let params = ExplorerParams {
            clearance_m: self.fp.circumscribed_m(),
            v_mps: self.base.limits.v_max,
            w_radps: self.base.limits.w_max,
            max_s: EXPLORE_MAX_S,
            max_m: EXPLORE_MAX_M,
            ..ExplorerParams::default()
        };
        self.stop(Status::Idle);
        self.explorer = Explorer::new(params, Frontiers::default()).ok();
        self.next_view(from);
        self.explorer.is_some()
    }

    fn floor(&self) -> Grid<i8> {
        wide_floor(self.mapper.map(), V0_BOX_M[3] + PAD_M)
    }

    /// Ask the explorer where to go now.
    fn next_view(&mut self, q: Pose2) {
        let known = Known::of_floor(self.floor());
        let Some(explorer) = self.explorer.as_mut() else { return };
        let cost = std::cell::OnceCell::new();
        let (planner, map, params) = (&mut self.planner, self.mapper.map(), &self.cost_params);
        let now_ns = self.ticks * TICK_NS;
        let mut routes = Vec::new();
        let step = explorer.step(now_ns, q, false, &known, |a, b| {
            let path = planner.plan(cost.get_or_init(|| costmap(map, params)), a, b).ok()?;
            routes.push((b, path.clone()));
            Some(path)
        });
        match step {
            Step::Go(goal) => match routes.into_iter().find(|(to, _)| *to == goal) {
                Some((_, path)) => self.set_out(goal, path, false),
                // A turn on the spot, or another heading of a spot it has a way to. Refused, the goal is judged at
                // the next step by what it has shown: nothing.
                None => {
                    if self.plan_to(q, goal, false).is_err() {
                        self.stop(Status::Driving);
                    }
                }
            },
            Step::Keep => {}
            Step::Done(End::NothingLeft | End::MaxTime | End::MaxDistance) => self.end(Status::ExploreDone),
            // More to see and no way to it from here, or not even a first goal.
            _ => self.end(Status::Blocked),
        }
    }

    fn end(&mut self, status: Status) {
        self.explorer = None;
        self.stop(status);
    }

    pub fn cancel(&mut self) {
        self.end(Status::Idle);
    }

    fn stop(&mut self, status: Status) {
        self.path.clear();
        self.goal = None;
        self.cmd = DiffTwist::ZERO;
        self.status = status;
    }

    /// One control tick at the base's pose (its axle, in the map frame). Sets `cmd`.
    pub fn tick(&mut self, q: Pose2, dt: f64) -> Status {
        self.ticks += 1;
        if self.crop.is_none() || self.ticks.is_multiple_of(CROP_EVERY) {
            self.crop = Some(crop_costmap(self.mapper.map(), q.x_m, q.y_m, CROP_CELLS, &self.cost_params));
            self.crop_age_ms = 0;
        } else {
            self.crop_age_ms += (dt * 1000.0) as u64;
        }
        if self.explorer.is_some() {
            if let Some(goal) = self.goal
                && self.ticks.is_multiple_of(LOOK_EVERY)
                && !edge_near(&self.floor(), goal, FRONTIER_REACH_M + 0.5)
            {
                self.goal = None;
            }
            if self.goal.is_none() {
                self.next_view(q);
            }
        }
        let Some(goal) = self.goal else {
            self.cmd = DiffTwist::ZERO;
            return self.status;
        };
        self.goal_ticks += 1;
        // A goal that is over: the explorer has the next one, at the next tick.
        let over = |nav: &mut Self, status: Status| {
            nav.stop(if nav.explorer.is_some() { Status::Driving } else { status });
            nav.status
        };
        if self.goal_ticks > self.goal_ticks_max {
            return over(self, Status::Blocked);
        }
        let crop = self.crop.as_ref().expect("crop set above");
        let replan = (self.ticks.is_multiple_of(CHECK_EVERY) && first_blocked(&self.path, crop, &self.fp).is_some())
            || self.stops >= STOPS_REPLAN;
        if replan && self.plan_to(q, goal, true).is_err() {
            return over(self, Status::Blocked);
        }
        let input = ControlInput {
            pose: q,
            path: &self.path,
            goal_yaw: if goal.theta_rad.is_nan() { way_in(&self.path).unwrap_or(q.theta_rad) } else { goal.theta_rad },
            crop: self.crop.as_ref(),
            movers: &[],
            dt,
            footprint: self.fp,
        };
        self.controller.prepare(&self.base, &input);
        let step = self.controller.step(&self.base, &input);
        let aimed = Aimed {
            cmd: step.cmd,
            turn_to: self.controller.turning_to(),
        };
        let (cmd, verdict) = guard_aimed(aimed, q, self.crop.as_ref(), self.crop_age_ms, &[], &self.base, &self.guard_params);
        self.verdict = match verdict {
            Verdict::Admit => 0,
            Verdict::Slowed => 1,
            Verdict::Limited => 2,
            Verdict::Stopped(_) => 3,
            _ => 4, // non-exhaustive: a verdict this wrapper doesn't know yet
        };
        if matches!(verdict, Verdict::Stopped(_)) {
            self.controller.note_stopped();
            self.stops += 1;
        } else {
            self.stops = 0;
        }
        self.cmd = cmd;
        if self.controller.done() {
            return over(self, Status::Arrived);
        }
        self.status
    }
}

/// The heading of a path's last leg.
fn way_in(path: &[(f64, f64)]) -> Option<f64> {
    let last = path.windows(2).rfind(|w| w[0] != w[1])?;
    Some((last[1].1 - last[0].1).atan2(last[1].0 - last[0].0))
}

/// The seen floor a base this wide could stand on. Floor in gaps narrower than `2 * r_m` counts as occupied, so that nobody explores what
/// the lidar sees through them: the slits between the pallets of a rack. Specks that no ray has met count as seen.
pub fn wide_floor(map: &Grid<i8>, r_m: f64) -> Grid<i8> {
    let cell = |&c: &i8| FloorCell {
        range: c,
        sight: if is_free(c) { Sight::Floor } else { Sight::Never },
        driven: false,
    };
    let cells = Grid {
        origin_x: map.origin_x,
        origin_y: map.origin_y,
        res: map.res,
        width: map.width,
        height: map.height,
        data: map.data.iter().map(cell).collect(),
    };
    let mut floor = Known::new(&cells, SPECK_M).floor().clone();
    // An opening with a disc: where its middle fits, then what it covers from there.
    let (w, h, n) = (map.width as i64, map.height as i64, (r_m / map.res) as i64);
    let disc: Vec<(i64, i64)> =
        (-n..=n).flat_map(|dy| (-n..=n).map(move |dx| (dx, dy))).filter(|(dx, dy)| dx * dx + dy * dy <= n * n).collect();
    let near = |i: usize| {
        let (x, y) = (i as i64 % w, i as i64 / w);
        let on = move |(x, y): &(i64, i64)| (0..w).contains(x) && (0..h).contains(y);
        disc.iter().map(move |(dx, dy)| (x + dx, y + dy)).filter(on).map(move |(x, y)| (y * w + x) as usize)
    };
    let free: Vec<bool> = floor.data.iter().map(|&c| is_free(c)).collect();
    let fits: Vec<bool> = (0..free.len()).map(|i| free[i] && near(i).all(|j| free[j])).collect();
    for i in (0..free.len()).filter(|&i| free[i] && !fits[i]) {
        if !near(i).any(|j| fits[j]) {
            floor.data[i] = OCCUPIED_CELL;
        }
    }
    floor
}

/// Whether an edge of the seen floor is left within `reach_m` of `at`.
fn edge_near(floor: &Grid<i8>, at: Pose2, reach_m: f64) -> bool {
    let Some((cx, cy)) = floor.cell_of(at.x_m, at.y_m) else { return false };
    let n = (reach_m / floor.res) as usize;
    let (x0, x1) = (cx.saturating_sub(n).max(1), (cx + n).min(floor.width - 2));
    let (y0, y1) = (cy.saturating_sub(n).max(1), (cy + n).min(floor.height - 2));
    (y0..=y1).any(|y| {
        (x0..=x1).any(|x| {
            let unknown = |x: usize, y: usize| floor.at(x, y) == GRID_UNKNOWN;
            is_free(floor.at(x, y)) && (unknown(x - 1, y) || unknown(x + 1, y) || unknown(x, y - 1) || unknown(x, y + 1))
        })
    })
}

// ---- C ABI for the page ------------------------------------------------------------------------

struct Io {
    nav: Option<Nav>,
    scan: Vec<f64>,
    out: [f64; 8],
    path: Vec<f64>,
}

thread_local! {
    static IO: RefCell<Io> = const { RefCell::new(Io { nav: None, scan: Vec::new(), out: [0.0; 8], path: Vec::new() }) };
}

fn pose(x: f64, y: f64, yaw: f64) -> Pose2 {
    Pose2 {
        x_m: x,
        y_m: y,
        theta_rad: yaw,
    }
}

/// Start over with an empty map. 0 on success, -1 when the parameters are refused.
#[unsafe(no_mangle)]
pub extern "C" fn nav_init(
    origin_x: f64,
    origin_y: f64,
    res: f64,
    width: u32,
    height: u32,
    start_x: f64,
    start_y: f64,
    start_yaw: f64,
    v_max: f64,
    w_max: f64,
) -> i32 {
    let made = Nav::new(
        (origin_x, origin_y),
        res,
        (width as usize, height as usize),
        pose(start_x, start_y, start_yaw),
        v_max,
        w_max,
    );
    IO.with_borrow_mut(|io| match made {
        Ok(n) => {
            io.nav = Some(n);
            0
        }
        Err(_) => {
            io.nav = None;
            -1
        }
    })
}

/// A buffer of `n` ranges for the next [`nav_integrate`]; the page writes into it.
#[unsafe(no_mangle)]
pub extern "C" fn nav_scan_buffer(n: u32) -> *mut f64 {
    IO.with_borrow_mut(|io| {
        io.scan.resize(n as usize, f64::NAN);
        io.scan.as_mut_ptr()
    })
}

/// Integrate the scan buffer, taken from (x, y, yaw). Ranges: finite = a return, +inf = nothing
/// out to `max_range`, NaN = no reading. Cells newly seen, or -1 before `nav_init`.
#[unsafe(no_mangle)]
pub extern "C" fn nav_integrate(x: f64, y: f64, yaw: f64, angle_min: f64, angle_step: f64, max_range: f64) -> i32 {
    IO.with_borrow_mut(|io| {
        let scan = RangeScan {
            angle_min_rad: angle_min,
            angle_step_rad: angle_step,
            ranges_m: io.scan.clone(),
            max_range_m: max_range,
        };
        match io.nav.as_mut() {
            Some(n) => n.integrate(pose(x, y, yaw), &scan) as i32,
            None => -1,
        }
    })
}

/// Drive to a pose, with a NaN heading to a place. 1 when a path was found; when not, minus nav-rs's `PlanError` code (its wire
/// codes: -2 off the map, -4 the goal in or too near an obstacle, -5 no way there, -6 no room to
/// turn), and 0 before `nav_init`.
#[unsafe(no_mangle)]
pub extern "C" fn nav_goal(x: f64, y: f64, yaw: f64, gx: f64, gy: f64, gyaw: f64) -> i32 {
    IO.with_borrow_mut(|io| {
        io.nav.as_mut().map_or(0, |n| match n.set_goal(pose(x, y, yaw), pose(gx, gy, gyaw)) {
            Ok(()) => 1,
            Err(e) => -(e as i32),
        })
    })
}

/// Explore from (x, y, yaw). 1 when a frontier goal was set, 0 when none is left, -1 when some
/// are left but no plan reaches them from here.
#[unsafe(no_mangle)]
pub extern "C" fn nav_explore(x: f64, y: f64, yaw: f64) -> i32 {
    IO.with_borrow_mut(|io| {
        io.nav.as_mut().map_or(0, |n| match n.explore(pose(x, y, yaw)) {
            true => 1,
            false if n.status == Status::Blocked => -1,
            false => 0,
        })
    })
}

#[unsafe(no_mangle)]
pub extern "C" fn nav_cancel() {
    IO.with_borrow_mut(|io| {
        if let Some(n) = io.nav.as_mut() {
            n.cancel();
        }
    });
}

/// One tick at the axle pose. Returns the status; the output buffer then holds
/// [v, w, verdict (0 admit, 1 slowed, 2 limited, 3 stopped), goal x, goal y, goal yaw, has goal, exploring].
#[unsafe(no_mangle)]
pub extern "C" fn nav_tick(x: f64, y: f64, yaw: f64, dt: f64) -> i32 {
    IO.with_borrow_mut(|io| {
        let Some(n) = io.nav.as_mut() else { return -1 };
        let s = n.tick(pose(x, y, yaw), dt) as i32;
        let g = n.goal();
        io.out = [
            n.cmd.v,
            n.cmd.w,
            n.verdict as f64,
            g.map_or(f64::NAN, |g| g.x_m),
            g.map_or(f64::NAN, |g| g.y_m),
            g.map_or(f64::NAN, |g| g.theta_rad),
            f64::from(u8::from(g.is_some())),
            f64::from(u8::from(n.exploring())),
        ];
        s
    })
}

#[unsafe(no_mangle)]
pub extern "C" fn nav_out() -> *const f64 {
    IO.with_borrow(|io| io.out.as_ptr())
}

/// The kept path as x0, y0, x1, y1, ...; its point count is [`nav_path_len`].
#[unsafe(no_mangle)]
pub extern "C" fn nav_path() -> *const f64 {
    IO.with_borrow_mut(|io| {
        let flat: Vec<f64> = io.nav.as_ref().map_or_else(Vec::new, |n| n.path().iter().flat_map(|&(x, y)| [x, y]).collect());
        io.path = flat;
        io.path.as_ptr()
    })
}

#[unsafe(no_mangle)]
pub extern "C" fn nav_path_len() -> u32 {
    IO.with_borrow(|io| (io.path.len() / 2) as u32)
}

/// The map's cells, int8 log-odds row by row from the origin (-128 unknown, < 0 free, > 0 occupied).
#[unsafe(no_mangle)]
pub extern "C" fn nav_map() -> *const i8 {
    IO.with_borrow(|io| io.nav.as_ref().map_or(std::ptr::null(), |n| n.map().data.as_ptr()))
}
