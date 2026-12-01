// Output: "n=0001 hex=10 bool=true say=\"mark1\" %\n"
package main

import "fmt"

func main() {
	fmt.Printf("n=%04d hex=%x bool=%t say=%q %%\n", 1, 16, true, "mark1")
}
