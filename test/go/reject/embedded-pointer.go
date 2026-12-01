// Refuse: unsupported embedded pointer field
package main

type T int
type S struct{ *T }

func main() {}
