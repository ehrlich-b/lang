const std = @import("std");
fn prefix(items: []const u16) u16 { return items[0] + items[1]; }

pub fn main() void {
    std.debug.print("{d}\n", .{prefix(&.{12, 23, 34})});
}
