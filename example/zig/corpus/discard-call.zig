const std = @import("std");
fn tapped(value: u8) u8 {
    std.debug.print("{d}\n", .{value});
    return value;
}

pub fn main() void {
    _ = tapped(6);
}
