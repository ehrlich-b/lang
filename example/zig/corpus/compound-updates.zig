const std = @import("std");

pub fn main() void {
    var n: i16 = 5;
    n *= 4;
    n -= 3;
    n += 7;
    std.debug.print("{d}\n", .{n});
}
