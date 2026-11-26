const std = @import("std");
const Mode = enum { off, on };

pub fn main() void {
    const selected: Mode = .off;
    std.debug.print("{} {}\n", .{selected == .on, selected != Mode.on});
}
