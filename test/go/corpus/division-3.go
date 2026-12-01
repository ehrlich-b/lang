// Output: "-4 -2 0\n"
package main

import "fmt"

func main() {
	a := int32(-18)
	b := int32(4)
	c := uint32(1)
	fmt.Println(a/b, a%b, c>>32)
}
