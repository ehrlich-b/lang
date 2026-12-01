// Output: "-4 -1 0\n"
package main

import "fmt"

func main() {
	a := int16(-17)
	b := int16(4)
	c := uint16(1)
	fmt.Println(a/b, a%b, c>>16)
}
