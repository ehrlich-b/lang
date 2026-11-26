const std = @import("std");
fn data() []const i16 { return &.{-9, 20, 2}; }

pub fn main() void {
    const items = data();
    std.debug.print("{d} {d}\n", .{items.len, items[1]});
}
