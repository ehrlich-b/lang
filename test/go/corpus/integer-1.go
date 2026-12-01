// Output: "-128 0 255\n"
package main

import "fmt"

func main() {
	s := int8(127)
	u := uint8(255)
	s++
	fmt.Println(s, u+1, u)
}
