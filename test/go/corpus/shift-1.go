// Output: "80 255 240\n"
package main

import "fmt"

func main() {
	x := uint8(5)
	shift := uint(4)
	shifted := x << shift
	mask := ^uint8(0)
	fmt.Println(shifted, mask, mask&^15)
}
