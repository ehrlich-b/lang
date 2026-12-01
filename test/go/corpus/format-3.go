// Output: "n=0003 hex=12 bool=true say=\"mark3\" %\n"
package main

import "fmt"

func main() {
	fmt.Printf("n=%04d hex=%x bool=%t say=%q %%\n", 3, 18, true, "mark3")
}
