function read_switch_links(swname) {
    let links = {};
    if (swname != "switch0") return links;
    for (let p = 1; p <= 5; p++) {
        let line = command("/sbin/swconfig dev switch0 port " + p + " get link 2>/dev/null");
        if (!line) continue;
        let up = !!match(line, /link:up/);
        let sm = match(line, /speed:([0-9]+)base/);
        links[p] = { up, speed: up && sm ? +sm[1] : null, duplex: up ? (match(line, /full-duplex/) ? "full" : "half") : null };
    }
    return links;
}
