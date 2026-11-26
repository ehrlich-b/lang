const std = @import("std");
fn add(a: i16, b: u8) i16 { return a + b; }

pub fn main() void {
    std.debug.print("{d}\n", .{add(-1, 255)});
}
