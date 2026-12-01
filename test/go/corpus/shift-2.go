// Output: "96 65535 65520\n"
package main

import "fmt"

func main() {
	x := uint16(6)
	shift := uint(4)
	shifted := x << shift
	mask := ^uint16(0)
	fmt.Println(shifted, mask, mask&^15)
}
