const std = @import("std");

pub fn main() void {
    const n: i16 = -2;
    std.debug.print("{} {} {} {} {} {}\n", .{n < 4, n > 4, n <= -2, n >= -2, n == -2, n != -2});
}
