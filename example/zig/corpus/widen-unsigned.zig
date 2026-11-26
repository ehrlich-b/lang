const std = @import("std");
fn widen(value: u8) u32 { return value + @as(u32, 3); }

pub fn main() void {
    std.debug.print("{d}\n", .{widen(249)});
}
