package main

import (
	"bytes"
	"math/rand"
	"testing"
)

func TestInsertChangesOnlyItsPart(t *testing.T) {
	old := make([]byte, 2_000_000)
	rand.New(rand.NewSource(1)).Read(old)
	new := append(append(append([]byte{}, old[:900_000]...), 7, 7, 7), old[900_000:]...)
	list := func(d []byte) (map[string]bool, int) {
		var b bytes.Buffer
		if err := write(bytes.NewReader(d), &b); err != nil {
			t.Fatal(err)
		}
		raw, total, out := b.Bytes()[5:], 0, map[string]bool{}
		for i := 0; i < len(raw); i += 12 {
			out[string(raw[i:i+12])] = true
			total += int(raw[i+10])<<8 | int(raw[i+11])
		}
		return out, total
	}
	a, na := list(old)
	b, nb := list(new)
	if na != len(old) || nb != len(new) || len(b) < 100 {
		t.Fatal(na, nb, len(b))
	}
	fresh := 0
	for k := range b {
		if !a[k] {
			fresh++
		}
	}
	if fresh > 3 {
		t.Fatalf("promenjeno %d od %d", fresh, len(b))
	}
}
