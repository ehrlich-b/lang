// Output: "雪4\tstar 9 233\n"
package main

import "fmt"

func main() {
	s := `雪4` + "\tstar"
	fmt.Println(s, len(s), s[0])
}
