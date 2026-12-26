mod util;

use util::{describe, Point};

fn main() {
    let p = Point { x: 1, y: 2 };
    println!("{}", describe(&p));
}
