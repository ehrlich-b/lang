// Output: "-32768 0 65535\n"
package main

import "fmt"

func main() {
	s := int16(32767)
	u := uint16(65535)
	s++
	fmt.Println(s, u+1, u)
}
