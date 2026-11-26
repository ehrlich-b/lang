const std = @import("std");

pub fn main() void {
    std.debug.print("{d}\n", .{30 - 9 - 4});
}
