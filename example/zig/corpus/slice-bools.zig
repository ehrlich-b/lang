const std = @import("std");

pub fn main() void {
    const flags: []const bool = &.{true, false, true, true};
    var enabled: u8 = 0;
    for (flags) |flag| { if (flag) { enabled += 1; } }
    std.debug.print("{d} {}\n", .{enabled, flags[1]});
}
