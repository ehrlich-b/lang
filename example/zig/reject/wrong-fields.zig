const S = struct { x: u8, y: u8 };
pub fn main() void { _ = S{ .x = 1, .z = 2 }; }
