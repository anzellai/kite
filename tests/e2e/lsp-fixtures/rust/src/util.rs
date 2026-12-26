pub struct Point {
    pub x: i32,
    pub y: i32,
}

/// Returns the point as text.
pub fn describe(p: &Point) -> String {
    format!("{},{}", p.x, p.y)
}
