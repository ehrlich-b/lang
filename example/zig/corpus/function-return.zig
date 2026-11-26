const std = @import("std");
fn square(x: u16) u16 { return x * x; }

pub fn main() void {
    std.debug.print("{d}\n", .{square(12)});
}
