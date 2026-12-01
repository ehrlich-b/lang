// Output: "body 13\nlate 13\nearly 3\n"
package main

import "fmt"

func main() {
	x := 3
	defer fmt.Println("early", x)
	defer func() { fmt.Println("late", x) }()
	x += 10
	fmt.Println("body", x)
}
