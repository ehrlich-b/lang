const std = @import("std");
const Shade = enum { red, green };
const State = struct { active: bool, shade: Shade };

pub fn main() void {
    const state = State{ .active = true, .shade = .green };
    std.debug.print("{} {}\n", .{state.active, state.shade == Shade.green});
}
