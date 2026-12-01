// Output: "body 15\nlate 15\nearly 5\n"
package main

import "fmt"

func main() {
	x := 5
	defer fmt.Println("early", x)
	defer func() { fmt.Println("late", x) }()
	x += 10
	fmt.Println("body", x)
}
