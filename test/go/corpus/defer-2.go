// Output: "body 12\nlate 12\nearly 2\n"
package main

import "fmt"

func main() {
	x := 2
	defer fmt.Println("early", x)
	defer func() { fmt.Println("late", x) }()
	x += 10
	fmt.Println("body", x)
}
