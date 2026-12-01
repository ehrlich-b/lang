// Output: "1.250 10.0 7\n"
package main

import "fmt"

func main() {
	v := float64(5)
	fmt.Printf("%.3f %.1f %d\n", v/4., v*2e0, int(v)+2)
}
