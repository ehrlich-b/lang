const std = @import("std");

pub fn main() void {
    std.debug.print("{d} {d}\n", .{3 + 4 * 5, (3 + 4) * 5});
}
