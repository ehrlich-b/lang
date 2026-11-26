const std = @import("std");
fn add(a: u8, b: u8,) u8 { return a + b; }

pub fn main() void {
    std.debug.print("{d}\n", .{add(1, 2,),},);
}
