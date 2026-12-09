"""Thêm 20 cụm thoại/slang/thành ngữ cho MỖI kịch bản Speaking (5 kịch bản = 100 cụm).

Không đổi schema: cụm gắn kịch bản bằng tag "scn:<khoá>" trong slang_phrases.topic_tags (speaking_service.SCENARIO_TAGS ánh xạ tên
kịch bản -> khoá). Chạy lặp lại an toàn (cụm đã có chỉ được gắn thêm tag). source_reference chỉ là từ điển CẦN ĐỐI CHIẾU trước khi
trích dẫn trong báo cáo.

Chạy (trong container api):
  docker exec -e PYTHONPATH=/app lumina_api python -m app.scripts.seed_scenario_phrases
"""
import asyncio

from sqlalchemy import select

from app.database import get_session_factory
from app.models.speaking import SlangPhrase

CAM = "Cambridge Dictionary"

# khoá -> [(phrase, meaning, example, formality)]
PHRASES = {
	"restaurant": [
		("I'll have the", "I choose this dish", "I'll have the grilled salmon, please.", "neutral"),
		("what's the special today", "asking for the dish the restaurant recommends today", "What's the special today?", "neutral"),
		("I'm allergic to", "telling staff about a food you cannot eat", "I'm allergic to peanuts.", "neutral"),
		("could we get a few more minutes", "asking the waiter to come back later", "Could we get a few more minutes to decide?", "neutral"),
		("is it spicy", "asking if a dish has hot flavour", "Is the curry spicy?", "neutral"),
		("on the side", "served separately from the main dish", "Can I have the sauce on the side?", "neutral"),
		("to go", "food packed to take away", "Two burgers to go, please.", "casual"),
		("could we split the bill", "asking to pay separately", "Could we split the bill, please?", "neutral"),
		("it's on the house", "free, paid by the restaurant", "The dessert is on the house.", "casual"),
		("I'm starving", "I am very hungry", "I'm starving, let's order now.", "casual"),
		("dig in", "start eating", "The food is here, dig in!", "casual"),
		("that hit the spot", "it was exactly what I needed (food or drink)", "That soup really hit the spot.", "casual"),
		("I'm stuffed", "I have eaten too much", "No dessert for me, I'm stuffed.", "casual"),
		("could I get a refill", "asking for more of a drink", "Could I get a refill, please?", "neutral"),
		("how is it cooked", "asking about cooking method", "How is the chicken cooked?", "neutral"),
		("medium rare", "steak cooked with a little pink inside", "I'd like my steak medium rare.", "neutral"),
		("I'm good, thanks", "no more for me, thank you", "Another drink? - I'm good, thanks.", "casual"),
		("we're ready to order", "telling the waiter you have decided", "We're ready to order now.", "neutral"),
		("keep the change", "do not give me the small money back", "Here you go, keep the change.", "neutral"),
		("a table for two", "asking for a seat for two people", "A table for two, please.", "neutral"),
	],
	"interview": [
		("thank you for having me", "polite thanks at the start of an interview", "Thank you for having me today.", "formal"),
		("I'm a quick learner", "I learn new things fast", "I'm a quick learner and enjoy new challenges.", "neutral"),
		("my greatest strength is", "starting to talk about your best quality", "My greatest strength is teamwork.", "formal"),
		("I'm passionate about", "I care a lot about this", "I'm passionate about digital marketing.", "neutral"),
		("hands-on experience", "practical experience, not only theory", "I have hands-on experience with social media campaigns.", "neutral"),
		("a team player", "someone who works well with others", "I see myself as a team player.", "neutral"),
		("step out of my comfort zone", "try things that feel difficult", "I like to step out of my comfort zone.", "neutral"),
		("I'm eager to", "I really want to", "I'm eager to learn from your team.", "formal"),
		("meet the deadline", "finish work on time", "I always meet the deadline.", "neutral"),
		("go the extra mile", "do more than is expected", "I'm willing to go the extra mile for clients.", "neutral"),
		("work under pressure", "do good work when it is stressful", "I can work under pressure.", "neutral"),
		("in my previous role", "at my last job", "In my previous role, I managed a small project.", "formal"),
		("I'm drawn to", "something attracts me", "I'm drawn to your company's creative culture.", "formal"),
		("a good fit", "suitable for the job or team", "I believe I'm a good fit for this role.", "neutral"),
		("take initiative", "start doing something without being told", "I like to take initiative at work.", "neutral"),
		("a steep learning curve", "something hard to learn at first", "It was a steep learning curve, but I enjoyed it.", "neutral"),
		("could you tell me more about", "asking for more details politely", "Could you tell me more about the team?", "formal"),
		("what would a typical day look like", "asking about daily work", "What would a typical day look like in this role?", "neutral"),
		("I look forward to hearing from you", "formal end of an interview", "Thank you again. I look forward to hearing from you.", "formal"),
		("hit the ground running", "start work well and fast", "I'm ready to hit the ground running.", "casual"),
	],
	"classmate": [
		("what's your major", "asking which subject someone studies", "What's your major?", "casual"),
		("we're in the same boat", "we are in the same difficult situation", "I'm lost too, so we're in the same boat.", "casual"),
		("I'm into", "I like this a lot", "I'm into photography.", "casual"),
		("what do you do for fun", "asking about hobbies", "So, what do you do for fun?", "casual"),
		("me too", "I feel or do the same", "I love pizza. - Me too!", "casual"),
		("same here", "I feel the same way", "I'm nervous about the test. - Same here.", "casual"),
		("no kidding", "really? (surprise)", "You live next door? No kidding!", "casual"),
		("let's hang out sometime", "inviting someone to spend time together", "Let's hang out sometime after class.", "casual"),
		("I'm a bit shy", "I feel nervous with new people", "I'm a bit shy at first.", "casual"),
		("where are you from", "asking someone's hometown", "Where are you from originally?", "casual"),
		("we should study together", "suggesting studying as a pair", "We should study together for the exam.", "casual"),
		("I'm swamped this week", "I have too much work", "I'm swamped this week with assignments.", "casual"),
		("cram for the exam", "study a lot in a short time", "I have to cram for the exam tonight.", "casual"),
		("pull an all-nighter", "stay up all night to study or work", "I pulled an all-nighter for the project.", "casual"),
		("skip class", "not go to a lesson", "I never skip class.", "casual"),
		("what do you think of the teacher", "asking for an opinion about the teacher", "What do you think of the teacher so far?", "casual"),
		("could I borrow your notes", "asking to use someone's notes", "Could I borrow your notes from Monday?", "casual"),
		("it was nice meeting you", "polite goodbye to a new person", "It was nice meeting you, see you tomorrow!", "casual"),
		("let's swap numbers", "exchange phone numbers", "Let's swap numbers so we can chat.", "casual"),
		("we really hit it off", "we quickly became friends", "We really hit it off at orientation.", "casual"),
	],
	"return": [
		("I'd like to return this", "saying you want to give a product back", "I'd like to return this headset.", "neutral"),
		("it's defective", "it has a fault from the factory", "The product is defective.", "neutral"),
		("it stopped working", "it worked before but not now", "It stopped working after two days.", "neutral"),
		("I have the receipt", "I can prove I bought it", "I have the receipt right here.", "neutral"),
		("I'd like a refund", "asking for money back", "I'd like a refund, please.", "neutral"),
		("could I exchange it", "asking for another item instead", "Could I exchange it for a new one?", "neutral"),
		("it's still under warranty", "the maker still promises to repair or replace it", "It's still under warranty.", "neutral"),
		("it doesn't match the description", "the product is not what the website said", "It doesn't match the description online.", "neutral"),
		("I'm afraid there's a problem", "a polite way to start a complaint", "I'm afraid there's a problem with this headset.", "formal"),
		("this is the second time", "complaining it happened before", "This is the second time it has broken.", "neutral"),
		("it fell apart", "it broke into pieces", "The strap fell apart in a week.", "casual"),
		("it's not what I expected", "it is worse than I thought", "Sorry, it's not what I expected.", "neutral"),
		("I'd like to speak to the manager", "asking for the person in charge", "I'd like to speak to the manager, please.", "formal"),
		("store credit", "money you can only spend in that shop", "Could I get store credit instead?", "neutral"),
		("a full refund", "all the money back", "I'm asking for a full refund.", "formal"),
		("I understand your policy, but", "polite way to disagree with a rule", "I understand your policy, but the item is broken.", "formal"),
		("it's a rip-off", "it costs too much for what it is", "Honestly, it's a rip-off.", "casual"),
		("let me see what I can do", "I will try to help", "Let me see what I can do for you.", "neutral"),
		("I apologize for the trouble", "polite apology from the shop", "I apologize for the trouble with your order.", "formal"),
		("that works for me", "that solution is fine", "A replacement works for me.", "casual"),
	],
	"coffee": [
		("can I get a", "a casual way to order", "Can I get a medium latte?", "casual"),
		("for here or to go", "staff asking if you will drink inside", "For here or to go?", "casual"),
		("iced or hot", "staff asking about the drink temperature", "Would you like that iced or hot?", "casual"),
		("make it a large", "change the size to large", "Make it a large, please.", "casual"),
		("with oat milk", "using oat milk instead of cow's milk", "A flat white with oat milk, please.", "neutral"),
		("no sugar", "without sugar", "Black coffee, no sugar.", "casual"),
		("extra shot", "one more portion of espresso", "A latte with an extra shot, please.", "neutral"),
		("what do you recommend", "asking staff to suggest a drink", "What do you recommend for someone who likes sweet drinks?", "neutral"),
		("I need my caffeine fix", "I really need coffee", "I need my caffeine fix this morning.", "casual"),
		("I'm running on empty", "I am very tired", "I'm running on empty, so make it strong.", "casual"),
		("a pick-me-up", "a drink or food that gives energy", "I need a pick-me-up.", "casual"),
		("the usual", "the order you always have", "The usual, please.", "casual"),
		("is that all", "staff asking if you want anything else", "Is that all for you today?", "neutral"),
		("anything else", "staff asking about more items", "Anything else I can get you?", "neutral"),
		("it's on the house", "free, paid by the shop", "Your cookie is on the house.", "casual"),
		("could you hold the whipped cream", "asking for no whipped cream", "Could you hold the whipped cream?", "neutral"),
		("what size", "asking drink size", "What size would you like?", "neutral"),
		("name for the order", "staff asking your name for the cup", "Can I get a name for the order?", "casual"),
		("grab a coffee", "have a coffee, often with someone", "Let's grab a coffee after class.", "casual"),
		("keep the change", "do not give me the small money back", "Here you go, keep the change.", "neutral"),
	],
}


async def main() -> None:
	async with get_session_factory()() as db:
		added = tagged = 0
		for key, rows in PHRASES.items():
			tag = f"scn:{key}"
			for phrase, meaning, example, formality in rows:
				existing = (await db.execute(select(SlangPhrase).where(SlangPhrase.phrase_text.ilike(phrase)))).scalars().first()
				if existing is not None:
					# Cụm đã có (ví dụ "what do you recommend", "keep the change" ở kịch bản khác): chỉ gắn thêm tag để dùng chung.
					if tag not in (existing.topic_tags or []):
						existing.topic_tags = [*(existing.topic_tags or []), tag]
						tagged += 1
					continue
				db.add(SlangPhrase(phrase_text=phrase, meaning=meaning, example_sentence=example, formality_level=formality, topic_tags=[tag, "everyday"], source_reference=CAM))
				await db.flush()  # lần sau cùng phiên chạy thấy cụm vừa thêm (trùng giữa 2 kịch bản)
				added += 1
		await db.commit()
	print(f"Thêm {added} cụm, gắn tag thêm cho {tagged} cụm có sẵn")


if __name__ == "__main__":
	asyncio.run(main())
