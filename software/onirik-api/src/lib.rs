//! Robot API: the same interface for the real robot and the simulation.

/// A check the robot runs on every round, written in plain language.
#[derive(Debug, Clone)]
pub struct Check {
    pub description: String,
}

/// One change detected between two rounds.
#[derive(Debug, Clone)]
pub struct Change {
    pub label: String,
    pub location: [f32; 2],
}

/// Backend-agnostic robot interface (hardware or simulation).
pub trait Robot {
    /// Build or update the site map.
    fn map_site(&mut self) -> Result<(), String>;
    /// Run the taught route once and return what changed since the last round.
    fn run_round(&mut self, checks: &[Check]) -> Result<Vec<Change>, String>;
}
