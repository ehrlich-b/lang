// Output: "body 14\nlate 14\nearly 4\n"
package main

import "fmt"

func main() {
	x := 4
	defer fmt.Println("early", x)
	defer func() { fmt.Println("late", x) }()
	x += 10
	fmt.Println("body", x)
}
