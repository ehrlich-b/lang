const std = @import("std");
const Pair = struct { first: u8, second: u8, };

pub fn main() void {
    const p = Pair{ .second = 20, .first = 7 };
    std.debug.print("{d} {d}\n", .{p.first, p.second});
}
