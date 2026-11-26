const std = @import("std");
fn score(x: i8) u8 {
    return switch (x) { -1 => 3, 0 => 4, else => 9 };
}

pub fn main() void {
    std.debug.print("{d} {d} {d}\n", .{score(-1), score(0), score(11)});
}
