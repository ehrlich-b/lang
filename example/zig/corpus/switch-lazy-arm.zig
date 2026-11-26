const std = @import("std");
fn key() u8 {
    std.debug.print("key\n", .{});
    return 1;
}
fn valueFor(value: u16) u16 {
    std.debug.print("arm {d}\n", .{value});
    return value;
}

pub fn main() void {
    const value: u16 = switch (key()) { 1 => valueFor(12), else => valueFor(99) };
    std.debug.print("result {d}\n", .{value});
}
