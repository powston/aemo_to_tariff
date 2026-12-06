# Where settled-price test data comes from

Some tests pin the library to prices a retailer actually settled for a real
meter (for example LocalVolts 5-minute interval prices). Real data beats an
older expectation: when a settled interval and an old test disagree, the test
is corrected to the settled data and the comment says so.

These tests never name a customer, site, NMI or address. Instead they carry
anonymous tags:

- `meter:<12 hex>`: the utility meter the data came from.
- `src:<12 hex>`: the individual settled interval record (one 5-minute row).

Each tag is the first 12 hex digits of HMAC-SHA256 over `meter:<id>` or
`umr:<id>`, where `<id>` is Powston's internal database id. The key is private
to Powston and is not in this repository, so the tags cannot be reversed by
guessing ids, but Powston can recompute a tag to trace a test row to its
source record. A row's own values (interval end, spot price, settled price)
are copied into the test unchanged.
