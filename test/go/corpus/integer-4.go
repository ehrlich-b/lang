// Output: "-9223372036854775808 0 18446744073709551615\n"
package main

import "fmt"

func main() {
	s := int64(9223372036854775807)
	u := uint64(18446744073709551615)
	s++
	fmt.Println(s, u+1, u)
}
