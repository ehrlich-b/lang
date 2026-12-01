// Output: "雪5\tstar 9 233\n"
package main

import "fmt"

func main() {
	s := `雪5` + "\tstar"
	fmt.Println(s, len(s), s[0])
}
