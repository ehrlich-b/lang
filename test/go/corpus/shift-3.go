// Output: "112 4294967295 4294967280\n"
package main

import "fmt"

func main() {
	x := uint32(7)
	shift := uint(4)
	shifted := x << shift
	mask := ^uint32(0)
	fmt.Println(shifted, mask, mask&^15)
}
