const std = @import("std");

pub fn main() void {
    const items: []const u8 = &.{};
    for (items) |_| { std.debug.print("unreached\n", .{}); }
    std.debug.print("{d}\n", .{items.len});
}
