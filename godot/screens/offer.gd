extends RefCounted
## One offer in the shop: its kind on top, picture left, what it does right, and its price below. A thick border in its rarity's color, dashed
## for a Transfer, which widens into a tab with the rarity's name. A new card's picture is the card itself, drawn as on the discard pile.

const Parts = preload("res://parts/screen_parts.gd")
const Kit = preload("res://parts/kit.gd")
const FOOT := 27.0
const TOP := 26.0
const EDGE := 6.0
const CARD := Vector2(72, 104)  # a new card, about as large as on the discard pile
const PHONE_CARD := Vector2(68, 70)


static func paint(p: Parts, r: Rect2, offer: Dictionary, face: String, hot: bool) -> void:
	if hot:
		r.position -= Vector2(2, 4)
		p.poly(p.slant(r.grow(5), 8), Color.WHITE)
	else:
		p.poly(p.slant(Rect2(r.position + Vector2(4, 6), r.size), 8), Color(0, 0, 0, 0.6))
	p.poly(p.slant(r, 8), Parts.TILE_GRAY)
	var coach: bool = offer.kind == "ASSISTANT"  # its tab says what it is
	var full: bool = coach and offer.why != "" and offer.why != "NOT ENOUGH AP"
	var top := EDGE - 1
	var end := r.size.y - FOOT - EDGE + 1
	if not coach:
		p.poly(p.strip(r, 1, TOP), Parts.WELL)
		Kit.text(p, Kit.BOLD, kind(offer), r.get_center().x + 6, r.position.y + 15, 20, Color.WHITE, 0, r.size.x - 14)
		top = TOP
	if offer.kind == "NEW CARD":
		_new_card(p, r, offer, face, end)
		_edge(p, r, offer, full)
		return
	var tall := end - top - (38 if coach else 0)
	var wide := Parts.share(said(p, offer), r.size.x - 17, tall - 2, 0.38)
	var longest: bool = p.phone and wide < 0.2  # narrow lines close together, so its picture keeps its room
	var by := 0.74 if longest else 1.0
	wide = 0.32 if longest else wide
	var words := Rect2(r.position.x + r.size.x * wide + 9, r.position.y + top + 1, (r.size.x - 17) * (1 - wide), tall - 2)
	var photo := Rect2(r.position + Vector2(EDGE + 4, top), Vector2(r.size.x * wide - 6, tall))
	p.offer_art(offer, p.strip(r, top, photo.end.y - r.position.y, 0.0, wide), photo, face)
	if coach:
		p.tagged(offer.when, offer.line, Rect2(r.position.x + 10, r.position.y + end - 38, r.size.x - 18, 38), 0, 2, 19)
	p.stack(said(p, offer), words, 0, by, 0.85 if longest else 0.93)
	_edge(p, r, offer, full)


## Where its card stands on a new card's offer.
static func card_rect(p: Parts, r: Rect2) -> Rect2:
	return Rect2(r.position + Vector2(13, TOP + 1), PHONE_CARD if p.phone else CARD)


## The card as it lies on the match's discard pile, and its bonus beside it in words, so not on it too.
static func _new_card(p: Parts, r: Rect2, offer: Dictionary, face: String, end: float) -> void:
	var card := card_rect(p, r)
	p.face_up(card, {family = offer.family, effect = offer.name if offer.special else "", face = face})
	var left := card.end.x + (4 if p.phone else 6)
	p.stack(said(p, offer), Rect2(left, r.position.y + TOP + 1, r.end.x - EDGE + 1 - left, end - TOP - 2), 0, 0.73 if p.phone else 0.86, 0.85 if p.phone else 0.93)


## Its rarity, and its price or why it can't be had.
static func _edge(p: Parts, r: Rect2, offer: Dictionary, full: bool) -> void:
	var color: Color = Parts.RARITY[offer.rarity]
	p.poly(p.strip(r, r.size.y - EDGE - FOOT, r.size.y - 3, 0.01, 0.6), color)
	p.squeeze(Kit.BOLD, offer.rarity, r.position.x + (r.size.x - 68) / 2 + 2, r.end.y - EDGE - FOOT / 2 + 2, 20, Parts.BLACK, r.size.x - 84)
	var inside := p.slant(Rect2(r.position + Vector2(3, 3), r.size - Vector2(6, 6)), 7.6)
	if offer.kind == "TRANSFER":
		p.dashed_edge(inside, color, EDGE)
	else:
		p.poly(inside, Color.TRANSPARENT, color, EDGE)
	p.offer_state(r, offer)
	if full:  # what to do about it, in place of the price
		p.poly(p.strip(r, r.size.y - FOOT - EDGE, r.size.y - EDGE + 1, 0.03, 0.97), Parts.FLAG)
		Kit.text(p, Kit.BOLD, offer.why, r.get_center().x + 1, r.end.y - EDGE - FOOT / 2 + 1, 20, Color.WHITE, 0, r.size.x - 12)
	elif not offer.bought:
		p.price(plate(r), "%d AP" % offer.price, not offer.why)


## Where a price stands, a locked slot's too.
static func plate(r: Rect2) -> Rect2:
	return Rect2(r.end.x - 70, r.end.y - FOOT - EDGE, 66, FOOT + 3)


## What kind it is, and which play or player where that is short.
static func kind(offer: Dictionary) -> String:
	return ("NEW " if offer.name else "BASIC ") + offer.title if offer.kind == "NEW CARD" and not offer.special else "%s UPGRADE" % offer.title if offer.kind == "UPGRADE" else Parts.KINDS[offer.kind][0]


static func said(p: Parts, offer: Dictionary) -> Array:
	var line := Parts.number_first(offer.line)
	match offer.kind:
		"UPGRADE": return ([[line[0], p.lean, 38, Parts.GOLD]] if line[0] else []) + [[line[1], Kit.BOLD, 21 if line[0] else 20, Color.WHITE if line[0] else Parts.GOLD]]
		"ASSISTANT": return [[offer.title, Kit.BOLD, 20, Color.WHITE]]
		"TRANSFER": return [[offer.title, Kit.BOLD, 20, Color.WHITE], ["%d POWER" % offer.player.power, Kit.BOLD, 21, Parts.GOLD]]
		"SCHEME": return [[offer.title, Kit.BOLD, 20, Color.WHITE], [offer.line, Kit.BOLD, 20, Parts.GOLD]]
		"NEW CARD": return [[offer.name, Kit.BOLD, 20, Color.WHITE], [offer.line, Kit.BOLD, 20, Parts.GOLD]].slice(1 if offer.special else 0) if offer.name else []  # a special card's name is on the card
	return [[offer.line, Kit.BOLD, 20, Color.WHITE]]
