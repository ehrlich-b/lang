const std = @import("std");

pub fn main() void {
    var items: []const u8 = &.{4, 7};
    const old = items;
    items = &.{9};
    std.debug.print("{d} {d} {d}\n", .{old[0], items[0], items.len});
}
