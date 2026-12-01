// Output: "n=0004 hex=13 bool=true say=\"mark4\" %\n"
package main

import "fmt"

func main() {
	fmt.Printf("n=%04d hex=%x bool=%t say=%q %%\n", 4, 19, true, "mark4")
}
