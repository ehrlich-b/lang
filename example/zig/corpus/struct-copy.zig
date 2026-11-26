const std = @import("std");
const Cell = struct { value: u8 };

pub fn main() void {
    var cell = Cell{ .value = 3 };
    const old = cell;
    cell = Cell{ .value = 9 };
    std.debug.print("{d} {d}\n", .{old.value, cell.value});
}
