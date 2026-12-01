// Output: "-2147483648 0 4294967295\n"
package main

import "fmt"

func main() {
	s := int32(2147483647)
	u := uint32(4294967295)
	s++
	fmt.Println(s, u+1, u)
}
