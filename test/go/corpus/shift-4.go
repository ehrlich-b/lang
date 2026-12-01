// Output: "128 18446744073709551615 18446744073709551600\n"
package main

import "fmt"

func main() {
	x := uint64(8)
	shift := uint(4)
	shifted := x << shift
	mask := ^uint64(0)
	fmt.Println(shifted, mask, mask&^15)
}
