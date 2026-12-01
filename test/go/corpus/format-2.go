// Output: "n=0002 hex=11 bool=true say=\"mark2\" %\n"
package main

import "fmt"

func main() {
	fmt.Printf("n=%04d hex=%x bool=%t say=%q %%\n", 2, 17, true, "mark2")
}
