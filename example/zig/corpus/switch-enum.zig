const std = @import("std");
const Tier = enum { free, plus, pro };
fn rate(tier: Tier) u16 {
    return switch (tier) { .free => 0, .plus => 15, .pro => 40 };
}

pub fn main() void {
    std.debug.print("{d} {d} {d}\n", .{rate(Tier.free), rate(.plus), rate(.pro)});
}
