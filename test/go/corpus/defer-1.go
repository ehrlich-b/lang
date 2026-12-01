// Output: "body 11\nlate 11\nearly 1\n"
package main

import "fmt"

func main() {
	x := 1
	defer fmt.Println("early", x)
	defer func() { fmt.Println("late", x) }()
	x += 10
	fmt.Println("body", x)
}
