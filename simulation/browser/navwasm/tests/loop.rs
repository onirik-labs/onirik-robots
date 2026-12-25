//! The wrapper's loop on a kinematic base, natively: scans ray-marched through a known room
//! (nav-rs's `sim::room`), the base integrating the commanded twist. What the browser does with
//! MuJoCo and the simulated Mid-360, minus the physics.

use nav_rs::cells::GRID_UNKNOWN;
use nav_rs::costmap::costmap;
use nav_rs::explore::is_free;
use nav_rs::follow::{Base, DiffDriveBase, Limits};
use nav_rs::mapping::RangeScan;
use nav_rs::planner::PlanError;
use nav_rs::sim::{Rect, room};
use nav_rs::{Grid, Pose2};
use onirik_navwasm::{Nav, Status, v0_footprint, wide_floor};

const DT: f64 = 0.05;
const RANGE: f64 = 8.0;

/// Two rooms joined by a door (nav-rs's explore example).
const WALLS: [Rect; 7] = [
    (-0.1, -4.0, 0.1, -1.2),
    (-0.1, 0.4, 0.1, 4.0),
    (0.1, 1.0, 2.2, 1.1),
    (-4.0, -4.0, 4.0, -3.9),
    (-4.0, 3.9, 4.0, 4.0),
    (-4.0, -4.0, -3.9, 4.0),
    (3.9, -4.0, 4.0, 4.0),
];

fn scan(truth: &Grid<i8>, at: Pose2) -> RangeScan {
    let n = 360;
    let step = std::f64::consts::TAU / n as f64;
    let ranges_m = (0..n)
        .map(|i| {
            let a = at.theta_rad - std::f64::consts::PI + i as f64 * step;
            let mut d = 0.0;
            while d < RANGE {
                d += truth.res * 0.5;
                match truth.cell_of(at.x_m + d * a.cos(), at.y_m + d * a.sin()) {
                    Some((ix, iy)) if truth.at(ix, iy) > 0 => return d,
                    Some(_) => {}
                    None => return f64::INFINITY,
                }
            }
            f64::INFINITY
        })
        .collect();
    RangeScan {
        angle_min_rad: -std::f64::consts::PI,
        angle_step_rad: step,
        ranges_m,
        max_range_m: RANGE,
    }
}

fn hits_wall(truth: &Grid<i8>, q: Pose2) -> bool {
    v0_footprint().first_hit(&costmap(truth, &Default::default()), q.x_m, q.y_m, q.theta_rad).is_some()
}

struct World {
    truth: Grid<i8>,
    nav: Nav,
    q: Pose2,
    base: DiffDriveBase,
}

fn world(start: Pose2) -> World {
    world_at(start, 0.6)
}

fn world_at(start: Pose2, v_max: f64) -> World {
    let truth = room(8.0, 0.05, &WALLS);
    let nav = Nav::new((truth.origin_x, truth.origin_y), truth.res, (truth.width, truth.height), start, v_max, 1.2).unwrap();
    let base = DiffDriveBase {
        limits: Limits {
            v_max,
            w_max: 1.2,
            a_lin: 0.8,
            a_ang: 2.5,
        },
    };
    let mut w = World { truth, nav, q: start, base };
    let s = scan(&w.truth, w.q);
    w.nav.integrate(w.q, &s);
    w
}

impl World {
    /// Ticks until the navigator stops driving or `max` ticks. Contacts with the true walls.
    fn run(&mut self, max: usize) -> (usize, usize) {
        let mut contacts = 0;
        for t in 0..max {
            if t % 2 == 0 {
                let s = scan(&self.truth, self.q);
                self.nav.integrate(self.q, &s);
            }
            let st = self.nav.tick(self.q, DT);
            if st != Status::Driving {
                return (t, contacts);
            }
            self.q = self.base.step(self.q, self.nav.cmd, DT);
            contacts += usize::from(hits_wall(&self.truth, self.q));
        }
        (max, contacts)
    }
}

fn known(g: &Grid<i8>) -> usize {
    g.data.iter().filter(|&&c| c != GRID_UNKNOWN).count()
}

#[test]
fn drives_to_a_seen_goal_without_touching_a_wall() {
    let start = Pose2 { x_m: -2.5, y_m: -2.0, theta_rad: 0.0 };
    let mut w = world(start);
    let goal = Pose2 { x_m: -1.0, y_m: 1.5, theta_rad: 1.57 };
    assert_eq!(w.nav.set_goal(w.q, goal), Ok(()), "no plan to a goal in the seen room");
    let (_, contacts) = w.run(2000);
    assert_eq!(w.nav.status, Status::Arrived);
    assert!((w.q.x_m - goal.x_m).hypot(w.q.y_m - goal.y_m) < 0.2, "ended at {:?}", w.q);
    assert_eq!(contacts, 0);
}

#[test]
fn drives_to_a_goal_in_unseen_space_through_the_door() {
    let start = Pose2 { x_m: -2.5, y_m: -2.0, theta_rad: 0.0 };
    let mut w = world(start);
    // the east room, behind the wall: not seen from the start
    let goal = Pose2 { x_m: 2.5, y_m: -2.5, theta_rad: 0.0 };
    assert!(w.nav.map().cell_of(goal.x_m, goal.y_m).is_some_and(|(ix, iy)| w.nav.map().at(ix, iy) == GRID_UNKNOWN));
    assert_eq!(w.nav.set_goal(w.q, goal), Ok(()));
    let (_, contacts) = w.run(4000);
    assert_eq!(w.nav.status, Status::Arrived);
    assert!((w.q.x_m - goal.x_m).hypot(w.q.y_m - goal.y_m) < 0.2, "ended at {:?}", w.q);
    assert_eq!(contacts, 0);
}

#[test]
fn a_goal_in_a_wall_moves_to_where_the_base_fits_and_one_off_the_map_is_refused() {
    let start = Pose2 { x_m: -2.5, y_m: -2.0, theta_rad: 0.0 };
    let mut w = world(start);
    // inside the west wall, behind the start (seen by the first scan), facing it: the way the base gets there
    let goal = Pose2 { x_m: -3.95, y_m: -2.0, theta_rad: std::f64::consts::PI };
    assert_eq!(w.nav.set_goal(w.q, goal), Ok(()));
    let end = *w.nav.path().last().unwrap();
    let moved = (end.0 - goal.x_m).hypot(end.1 - goal.y_m);
    assert!(moved > 0.1 && moved < 0.55, "the path ends {moved:.2} m from the goal");
    assert_eq!(w.nav.set_goal(w.q, Pose2 { x_m: 9.0, y_m: 0.0, theta_rad: 0.0 }), Err(PlanError::GoalOffGrid));
    assert_eq!(w.nav.status, Status::NoPath);
    assert!(w.nav.goal().is_none());
}

#[test]
fn explores_both_rooms() {
    let start = Pose2 { x_m: -2.5, y_m: -2.0, theta_rad: 1.57 };
    let mut w = world(start);
    let before = known(w.nav.map());
    assert!(w.nav.explore(w.q));
    let mut contacts = 0;
    for _ in 0..40 {
        let (_, c) = w.run(4000);
        contacts += c;
        if w.nav.status == Status::ExploreDone {
            break;
        }
    }
    assert_eq!(w.nav.status, Status::ExploreDone);
    let after = known(w.nav.map());
    let free_truth = w.truth.data.iter().filter(|&&c| c <= 0).count();
    assert!(after > before);
    assert!(after as f64 > 0.9 * free_truth as f64, "known {after} of {free_truth} free cells");
    assert!(w.q.x_m > 0.0 || w.nav.map().data.iter().any(|&c| c != GRID_UNKNOWN), "never left the west room");
    assert_eq!(contacts, 0);
}

/// Close to two walls: a whole turn has no room, half a turn has. nav-rs 0.2 planned a way out and was held at the first turn.
#[test]
fn leaves_a_corner_without_room_for_a_whole_turn() {
    let start = Pose2 { x_m: -0.7, y_m: 3.45, theta_rad: 0.0 }; // the walls are at x = -0.1 and y = 3.9
    let mut w = world(start);
    assert!(v0_footprint().circumscribed_m() > 3.9 - start.y_m, "there is room for a whole turn");
    let goal = Pose2 { x_m: -2.5, y_m: -2.0, theta_rad: 0.0 };
    assert_eq!(w.nav.set_goal(w.q, goal), Ok(()));
    let (_, contacts) = w.run(2000);
    assert_eq!(w.nav.status, Status::Arrived, "at {:?}", w.q);
    assert!((w.q.x_m - goal.x_m).hypot(w.q.y_m - goal.y_m) < 0.2, "ended at {:?}", w.q);
    assert_eq!(contacts, 0);
}

/// A click on the page gives a place and no heading.
#[test]
fn drives_to_a_place_and_ends_facing_the_way_it_came() {
    let start = Pose2 { x_m: -2.5, y_m: -2.0, theta_rad: 0.0 };
    let mut w = world(start);
    let place = Pose2 { x_m: -2.5, y_m: 1.5, theta_rad: f64::NAN };
    assert_eq!(w.nav.set_goal(w.q, place), Ok(()));
    let (_, contacts) = w.run(2000);
    assert_eq!(w.nav.status, Status::Arrived);
    assert!((w.q.x_m - place.x_m).hypot(w.q.y_m - place.y_m) < 0.2, "ended at {:?}", w.q);
    assert!((w.q.theta_rad - 1.57).abs() < 0.3, "ended at {:?}", w.q);
    assert_eq!(contacts, 0);
}

/// A drive has the time that its path takes: at 0.1 m/s this one takes more than a minute, as a far shelf does at full speed.
#[test]
fn a_long_drive_is_not_given_up() {
    let mut w = world_at(Pose2 { x_m: -2.5, y_m: -2.0, theta_rad: 0.0 }, 0.1);
    let goal = Pose2 { x_m: 2.5, y_m: -2.5, theta_rad: 0.0 };
    assert_eq!(w.nav.set_goal(w.q, goal), Ok(()));
    let (ticks, _) = w.run(6000);
    assert!(ticks > 1200, "{ticks} ticks: too short a drive for this test");
    assert_eq!(w.nav.status, Status::Arrived, "after {ticks} ticks at {:?}", w.q);
}

/// The lidar looks through the slits between the pallets of a rack. What it sees there is no floor to explore; a door is.
#[test]
fn floor_seen_through_a_slit_is_not_floor_to_explore() {
    let mut map = Grid::new(0.0, 0.0, 0.05, 100, 100, GRID_UNKNOWN);
    let mut fill = |x: std::ops::Range<usize>, y: std::ops::Range<usize>, c: i8| y.for_each(|iy| x.clone().for_each(|ix| map.data[iy * 100 + ix] = c));
    fill(5..95, 5..50, -40); // the aisle
    fill(5..95, 50..52, 40); // the front of a rack,
    fill(30..32, 50..80, -40); // a slit in it, 0.1 m wide,
    fill(60..80, 50..80, -40); // and a door, 1 m wide
    fill(20..21, 20..21, GRID_UNKNOWN); // a speck that no ray has met
    let floor = wide_floor(&map, 0.327);
    assert!(is_free(floor.at(20, 20)) && is_free(floor.at(31, 30)));
    assert!((52..78).all(|y| !is_free(floor.at(30, y)) && !is_free(floor.at(31, y))));
    assert!((52..78).all(|y| is_free(floor.at(70, y))));
}
