const std = @import("std");
fn quot(x: u16, y: u16) u16 { return x / y; }
fn rem(x: u16, y: u16) u16 { return x % y; }

pub fn main() void {
    std.debug.print("{d} {d}\n", .{quot(29, 4), rem(29, 4)});
}
