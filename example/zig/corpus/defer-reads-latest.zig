const std = @import("std");

pub fn main() void {
    var value: u8 = 1;
    defer std.debug.print("last {d}\n", .{value});
    value += 2;
    std.debug.print("now {d}\n", .{value});
}
