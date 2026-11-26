const std = @import("std");
fn forward(x: i32) i32 { return after(x + 1); }
fn after(x: i32) i32 { return x * 3; }

pub fn main() void {
    std.debug.print("{d}\n", .{forward(7)});
}
