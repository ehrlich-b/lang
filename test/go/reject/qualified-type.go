// Refuse: unsupported package-qualified type
package main

import "time"

var elapsed time.Duration

func main() { _ = elapsed }
