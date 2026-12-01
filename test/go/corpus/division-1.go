// Output: "-4 0 0\n"
package main

import "fmt"

func main() {
	a := int8(-16)
	b := int8(4)
	c := uint8(1)
	fmt.Println(a/b, a%b, c>>8)
}
