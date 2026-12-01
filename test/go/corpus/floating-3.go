// Output: "0.750 6.0 5\n"
package main

import "fmt"

func main() {
	v := float64(3)
	fmt.Printf("%.3f %.1f %d\n", v/4., v*2e0, int(v)+2)
}
