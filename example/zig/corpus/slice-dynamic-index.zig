const std = @import("std");

pub fn main() void {
    const items: []const u32 = &.{3, 5, 13, 21};
    var index: usize = 0;
    while (index < items.len) : (index += 1) {
        std.debug.print("{d}\n", .{items[index]});
    }
}
