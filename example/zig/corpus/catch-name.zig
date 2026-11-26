const std = @import("std");

fn item() !void { return error.Broken; }

pub fn main() void {
    item() catch |failure| std.debug.print("failure={s}\n", .{@errorName(failure)});
}
