//! nav-rs in the browser simulator. The page (docs/src/scripts/sim/nav.js) owns the physics and the lidar; this
//! crate owns the map and the navigation, the `bring_your_own_loop` way:
//!
//! - every scan: [`Mapper::integrate`] builds the log-odds map from 2D range scans;
//! - every 50 ms tick: a costmap crop round the base, the controller (regulated pure pursuit), the
//!   guard on every twist, and a replan when the kept path is blocked;
//! - goals come from a click (a pose) or from frontier exploration ([`next_goals`]).
//!
//! The ABI is plain `extern "C"` on numbers and pointers into this module's memory, so the build
//! needs only `cargo build --target wasm32-unknown-unknown`: no wasm-bindgen, no JS glue generator.
//! One navigator per page, kept in a thread-local (the browser runs this on one thread).

use std::cell::RefCell;

use nav_rs::cells::GRID_UNKNOWN;
use nav_rs::controller::{ControlInput, Controller, ControllerSpec, LocalController};
use nav_rs::costmap::{CostParams, UnknownPolicy, costmap, crop_costmap};
use nav_rs::explore::next_goals;
use nav_rs::follow::{DiffDriveBase, DiffTwist, FollowParams, Limits};
use nav_rs::footprint::Footprint;
use nav_rs::guard::{Aimed, GuardParams, Verdict, guard_aimed};
use nav_rs::mapping::{Mapper, MapperParams, RangeScan};
use nav_rs::planner::{PlanError, PlanOpts, Turns, first_blocked, plan_turning};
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
/// Frontier search: clearance round a goal, the fewest cells a frontier counts with, and how
/// near is "already there".
const CLEARANCE_M: f64 = 0.6;
const MIN_CELLS: usize = 8;
const REACHED_M: f64 = 0.35;
/// A goal still running after this many ticks is given up (60 s at 20 Hz).
const GOAL_TICKS: u64 = 1200;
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
    follow: FollowParams,
    cost_params: CostParams,
    guard_params: GuardParams,
    opts: PlanOpts,
    controller: LocalController,
    crop: Option<Grid<u8>>,
    crop_age_ms: u64,
    path: Vec<(f64, f64)>,
    goal: Option<Pose2>,
    exploring: bool,
    skip: Vec<(f64, f64)>,
    revealed: usize,
    goal_ticks: u64,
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
            ..PlanOpts::default()
        };
        Ok(Self {
            mapper,
            fp,
            base: DiffDriveBase { limits },
            follow,
            cost_params,
            guard_params,
            opts,
            controller: LocalController::new(ControllerSpec::Rpp(follow)),
            crop: None,
            crop_age_ms: 0,
            path: Vec::new(),
            goal: None,
            exploring: false,
            skip: Vec::new(),
            revealed: 0,
            goal_ticks: 0,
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
        self.exploring
    }

    /// One 2D scan from `sensor` (its pose in the map frame). Cells newly seen.
    pub fn integrate(&mut self, sensor: Pose2, scan: &RangeScan) -> usize {
        let n = self.mapper.integrate(sensor, scan);
        self.revealed += n;
        n
    }

    fn plan_to(&mut self, from: Pose2, goal: Pose2) -> Result<(), PlanError> {
        let cost = costmap(self.mapper.map(), &self.cost_params);
        let turns = Turns::rpp(&self.follow, self.base.limits.v_max, from.theta_rad, goal.theta_rad);
        match plan_turning(&cost, (from.x_m, from.y_m), (goal.x_m, goal.y_m), &self.opts, &turns) {
            Ok(path) => {
                self.path = path;
                self.goal = Some(goal);
                self.controller.new_path();
                self.goal_ticks = 0;
                self.stops = 0;
                self.revealed = 0;
                self.status = Status::Driving;
                Ok(())
            }
            Err(e) => Err(e),
        }
    }

    /// Drive to `goal` from `from`. When no plan reaches it, the planner's reason (and status
    /// `NoPath`): the goal too near an obstacle, no way there, no room to turn, off the map.
    pub fn set_goal(&mut self, from: Pose2, goal: Pose2) -> Result<(), PlanError> {
        self.exploring = false;
        let planned = self.plan_to(from, goal);
        if planned.is_err() {
            self.stop(Status::NoPath);
        }
        planned
    }

    /// Explore: frontier goals one after another until none is left.
    pub fn explore(&mut self, from: Pose2) -> bool {
        self.exploring = true;
        self.skip.clear();
        self.next_frontier(from)
    }

    fn next_frontier(&mut self, from: Pose2) -> bool {
        let offered = next_goals(self.mapper.map(), from, CLEARANCE_M, MIN_CELLS, REACHED_M, &self.skip);
        let left = !offered.is_empty();
        for g in offered {
            if self.plan_to(from, g).is_ok() {
                return true;
            }
            self.skip.push((g.x_m, g.y_m));
        }
        self.exploring = false;
        // Frontiers that no plan reaches from here are not a finished map: the base is blocked,
        // most often where it has no room to turn, and says so rather than "map complete".
        self.stop(if left { Status::Blocked } else { Status::ExploreDone });
        false
    }

    pub fn cancel(&mut self) {
        self.exploring = false;
        self.stop(Status::Idle);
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
        let Some(goal) = self.goal else {
            self.cmd = DiffTwist::ZERO;
            return self.status;
        };
        self.goal_ticks += 1;
        let ended = |nav: &mut Self, done: Status, q: Pose2| {
            if nav.exploring {
                // a goal that showed nothing new would be offered again forever
                if nav.revealed == 0 {
                    nav.skip.push((goal.x_m, goal.y_m));
                }
                nav.next_frontier(q);
            } else {
                nav.stop(done);
            }
        };
        if self.goal_ticks > GOAL_TICKS {
            self.skip.push((goal.x_m, goal.y_m));
            ended(self, Status::Blocked, q);
            return self.status;
        }
        let crop = self.crop.as_ref().expect("crop set above");
        let replan = (self.ticks.is_multiple_of(CHECK_EVERY) && first_blocked(&self.path, crop, &self.fp).is_some())
            || self.stops >= STOPS_REPLAN;
        if replan && self.plan_to(q, goal).is_err() {
            ended(self, Status::Blocked, q);
            return self.status;
        }
        let input = ControlInput {
            pose: q,
            path: &self.path,
            goal_yaw: goal.theta_rad,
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
            ended(self, Status::Arrived, q);
            if self.goal.is_none() {
                self.cmd = DiffTwist::ZERO;
            }
        }
        self.status
    }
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

/// Drive to a pose. 1 when a path was found; when not, minus nav-rs's `PlanError` code (its wire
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
