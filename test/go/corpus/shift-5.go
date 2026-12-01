// Output: "144 18446744073709551615 18446744073709551600\n"
package main

import "fmt"

func main() {
	x := uint(9)
	shift := uint(4)
	shifted := x << shift
	mask := ^uint(0)
	fmt.Println(shifted, mask, mask&^15)
}
