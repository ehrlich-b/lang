const std = @import("std");

fn absent() !u8 { return error.Unavailable; }

pub fn main() void {
    std.debug.print("{} {}\n", .{absent() catch 2 + 3 == 5, absent() catch 0 == 1});
}
