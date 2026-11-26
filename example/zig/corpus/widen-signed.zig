const std = @import("std");
fn widen(value: i8) i32 { return value; }

pub fn main() void {
    std.debug.print("{d}\n", .{widen(-120)});
}
