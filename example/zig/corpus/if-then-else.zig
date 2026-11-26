const std = @import("std");
fn abs(x: i16) i16 { if (x < 0) { return -x; } else { return x; } }

pub fn main() void {
    std.debug.print("{d} {d}\n", .{abs(-22), abs(17)});
}
