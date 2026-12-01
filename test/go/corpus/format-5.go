// Output: "n=0005 hex=14 bool=true say=\"mark5\" %\n"
package main

import "fmt"

func main() {
	fmt.Printf("n=%04d hex=%x bool=%t say=%q %%\n", 5, 20, true, "mark5")
}
