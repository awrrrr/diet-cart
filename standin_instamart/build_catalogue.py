"""Generate standin_instamart/catalogue.json: a fictional Instamart-like catalogue with realistic
Bangalore prices (Nov 2026, approximate). Each product has pack variations like the real API.
Row format: (display name, brand, category, tags, [(pack, grams, mrp, offer), ...])"""
import json
from pathlib import Path

P = [
    # Dals & pulses
    ("Toor Dal", "Tata Sampann", "dals", "arhar tur pigeon pea", [("500 g", 500, 105, 92), ("1 kg", 1000, 205, 179)]),
    ("Toor Dal", "Fresho Organic", "dals", "arhar tur pigeon pea organic", [("1 kg", 1000, 240, 215)]),
    ("Moong Dal", "Tata Sampann", "dals", "yellow mung split", [("500 g", 500, 98, 86), ("1 kg", 1000, 190, 166)]),
    ("Chana Dal", "Tata Sampann", "dals", "bengal gram split", [("500 g", 500, 70, 62), ("1 kg", 1000, 135, 118)]),
    ("Masoor Dal", "Fresho", "dals", "red lentil", [("500 g", 500, 80, 69)]),
    ("Urad Dal", "Fresho", "dals", "black gram split white", [("500 g", 500, 95, 84)]),
    ("Whole Moong", "Fresho", "dals", "green gram sabut", [("500 g", 500, 90, 79)]),
    ("Kabuli Chana", "Fresho", "dals", "chickpeas chole white", [("500 g", 500, 95, 85)]),
    ("Kala Chana", "Fresho", "dals", "black chickpeas bengal gram whole", [("500 g", 500, 70, 61)]),
    ("Rajma Chitra", "Fresho", "dals", "kidney beans", [("500 g", 500, 110, 96)]),
    # Grains, millets, flours
    ("Sona Masoori Rice", "India Gate", "rice", "white rice raw", [("1 kg", 1000, 95, 82), ("5 kg", 5000, 450, 389)]),
    ("Brown Rice", "Daawat", "rice", "unpolished", [("1 kg", 1000, 175, 149)]),
    ("Basmati Rice", "India Gate", "rice", "long grain", [("1 kg", 1000, 210, 179)]),
    ("Poha Medium", "Fresho", "rice", "flattened rice aval beaten", [("500 g", 500, 50, 42)]),
    ("Whole Wheat Atta", "Aashirvaad", "flour", "chapati flour wheat", [("1 kg", 1000, 70, 62), ("5 kg", 5000, 320, 279)]),
    ("Multigrain Atta", "Aashirvaad", "flour", "high fibre wheat", [("1 kg", 1000, 92, 82)]),
    ("Maida", "Fresho", "flour", "refined flour all purpose", [("500 g", 500, 35, 30)]),
    ("Besan", "Tata Sampann", "flour", "gram flour chickpea", [("500 g", 500, 75, 66)]),
    ("Bombay Rava", "Fresho", "flour", "sooji semolina suji", [("500 g", 500, 45, 38)]),
    ("Ragi Flour", "24 Mantra Organic", "millets", "finger millet nachni", [("500 g", 500, 70, 61)]),
    ("Ragi Whole", "Fresho", "millets", "finger millet", [("500 g", 500, 55, 48)]),
    ("Jowar Flour", "Fresho", "millets", "sorghum", [("500 g", 500, 60, 52)]),
    ("Foxtail Millet", "Fresho", "millets", "navane kangni", [("500 g", 500, 85, 74)]),
    ("Little Millet", "Fresho", "millets", "samai sama", [("500 g", 500, 95, 82)]),
    ("Broken Wheat Dalia", "Fresho", "flour", "bulgur daliya", [("500 g", 500, 50, 44)]),
    ("Rolled Oats", "Quaker", "breakfast", "oats oatmeal", [("500 g", 500, 115, 99), ("1 kg", 1000, 215, 189)]),
    ("Quinoa", "True Elements", "millets", "", [("500 g", 500, 260, 219)]),
    ("Whole Wheat Bread", "Modern", "bakery", "brown bread", [("400 g", 400, 55, 52)]),
    ("White Sandwich Bread", "Modern", "bakery", "bread", [("400 g", 400, 45, 42)]),
    # Dairy & eggs
    ("Toned Milk", "Nandini", "dairy", "milk low fat", [("500 ml", 500, 27, 27), ("1 L", 1000, 54, 54)]),
    ("Full Cream Milk", "Nandini", "dairy", "milk whole", [("500 ml", 500, 33, 33)]),
    ("Fresh Curd", "Nandini", "dairy", "dahi yogurt", [("500 g", 500, 32, 32), ("1 kg", 1000, 62, 62)]),
    ("Low Fat Greek Yogurt", "Epigamia", "dairy", "curd dahi unsweetened plain", [("400 g", 400, 140, 125)]),
    ("Fresh Paneer", "Milky Mist", "dairy", "cottage cheese", [("200 g", 200, 95, 89), ("500 g", 500, 230, 209)]),
    ("Low Fat Paneer", "Milky Mist", "dairy", "cottage cheese light", [("200 g", 200, 110, 99)]),
    ("Ghee", "Nandini", "dairy", "clarified butter", [("200 ml", 180, 145, 140), ("500 ml", 455, 330, 315)]),
    ("Butter Salted", "Amul", "dairy", "butter", [("100 g", 100, 58, 58)]),
    ("Cheese Slices", "Amul", "dairy", "cheese", [("200 g", 200, 150, 140)]),
    ("Farm Eggs", "Fresho", "eggs", "egg white brown", [("6 pcs", 300, 54, 48), ("12 pcs", 600, 102, 92)]),
    ("Tofu", "Urban Platter", "dairy", "soya paneer", [("200 g", 200, 99, 89)]),
    # Vegetables (Fresho)
    ("Onion", "Fresho", "vegetables", "pyaz", [("500 g", 500, 32, 25), ("1 kg", 1000, 62, 48)]),
    ("Tomato Hybrid", "Fresho", "vegetables", "tamatar tomato", [("500 g", 500, 30, 24), ("1 kg", 1000, 58, 46)]),
    ("Potato", "Fresho", "vegetables", "aloo", [("1 kg", 1000, 45, 38)]),
    ("Sweet Potato", "Fresho", "vegetables", "shakarkandi", [("500 g", 500, 45, 38)]),
    ("Spinach", "Fresho", "vegetables", "palak leafy greens", [("250 g", 250, 30, 24)]),
    ("Methi Leaves", "Fresho", "vegetables", "fenugreek leafy greens", [("1 bunch", 100, 20, 16)]),
    ("Coriander Leaves", "Fresho", "vegetables", "dhania cilantro", [("100 g", 100, 15, 12)]),
    ("Curry Leaves", "Fresho", "vegetables", "kadi patta", [("50 g", 50, 10, 8)]),
    ("Mint Leaves", "Fresho", "vegetables", "pudina", [("100 g", 100, 15, 12)]),
    ("Green Chilli", "Fresho", "vegetables", "hari mirch chillies", [("100 g", 100, 12, 10)]),
    ("Ginger", "Fresho", "vegetables", "adrak", [("100 g", 100, 22, 18)]),
    ("Garlic", "Fresho", "vegetables", "lahsun", [("100 g", 100, 30, 25)]),
    ("Carrot Orange", "Fresho", "vegetables", "gajar carrot", [("500 g", 500, 40, 33)]),
    ("Beans French", "Fresho", "vegetables", "green beans", [("250 g", 250, 30, 25)]),
    ("Cabbage", "Fresho", "vegetables", "patta gobi", [("1 pc", 600, 35, 29)]),
    ("Cauliflower", "Fresho", "vegetables", "gobi phool", [("1 pc", 500, 40, 34)]),
    ("Broccoli", "Fresho", "vegetables", "", [("250 g", 250, 60, 49)]),
    ("Capsicum Green", "Fresho", "vegetables", "shimla mirch bell pepper", [("250 g", 250, 30, 25)]),
    ("Bottle Gourd", "Fresho", "vegetables", "lauki doodhi", [("1 pc", 700, 35, 29)]),
    ("Ridge Gourd", "Fresho", "vegetables", "turai heerekai", [("500 g", 500, 40, 33)]),
    ("Bhindi", "Fresho", "vegetables", "okra ladies finger", [("250 g", 250, 25, 21)]),
    ("Brinjal Purple", "Fresho", "vegetables", "baingan eggplant", [("500 g", 500, 35, 29)]),
    ("Cucumber", "Fresho", "vegetables", "kheera", [("500 g", 500, 30, 24)]),
    ("Beetroot", "Fresho", "vegetables", "chukandar", [("500 g", 500, 35, 29)]),
    ("Green Peas", "Fresho", "vegetables", "matar fresh", [("250 g", 250, 40, 34)]),
    ("Frozen Green Peas", "Safal", "frozen", "matar peas", [("500 g", 500, 80, 72)]),
    ("Mushroom Button", "Fresho", "vegetables", "mushrooms", [("200 g", 200, 55, 45)]),
    ("Drumstick", "Fresho", "vegetables", "moringa", [("250 g", 250, 30, 25)]),
    ("Pumpkin Yellow", "Fresho", "vegetables", "kaddu", [("500 g", 500, 30, 25)]),
    ("Sweet Corn", "Fresho", "vegetables", "corn cob", [("2 pcs", 400, 40, 34)]),
    ("Lemon", "Fresho", "vegetables", "nimbu lime", [("250 g", 250, 30, 25)]),
    ("Coconut Fresh", "Fresho", "vegetables", "nariyal", [("1 pc", 400, 45, 38)]),
    ("Grated Coconut", "Fresho", "vegetables", "coconut fresh", [("200 g", 200, 60, 52)]),
    # Fruits
    ("Banana Robusta", "Fresho", "fruits", "kela", [("1 kg", 1000, 70, 58)]),
    ("Apple Shimla", "Fresho", "fruits", "seb", [("4 pcs", 600, 160, 135)]),
    ("Guava", "Fresho", "fruits", "amrood", [("500 g", 500, 60, 50)]),
    ("Papaya", "Fresho", "fruits", "", [("1 pc", 900, 60, 50)]),
    ("Pomegranate", "Fresho", "fruits", "anar", [("500 g", 500, 140, 119)]),
    ("Orange Nagpur", "Fresho", "fruits", "santra", [("1 kg", 1000, 120, 99)]),
    # Oils
    ("Sunflower Oil", "Fortune", "oils", "refined cooking oil", [("1 L", 910, 175, 155)]),
    ("Cold Pressed Groundnut Oil", "Fresho", "oils", "peanut oil", [("1 L", 910, 320, 279)]),
    ("Mustard Oil", "Fortune", "oils", "sarson kachi ghani", [("1 L", 910, 195, 175)]),
    ("Coconut Oil", "Parachute", "oils", "", [("500 ml", 455, 160, 149)]),
    ("Olive Oil Pomace", "Figaro", "oils", "olive", [("500 ml", 455, 520, 449)]),
    # Spices & condiments
    ("Turmeric Powder", "Everest", "spices", "haldi", [("100 g", 100, 40, 36)]),
    ("Red Chilli Powder", "Everest", "spices", "lal mirch", [("100 g", 100, 50, 45)]),
    ("Coriander Powder", "Everest", "spices", "dhania", [("100 g", 100, 38, 34)]),
    ("Garam Masala", "Everest", "spices", "", [("100 g", 100, 85, 78)]),
    ("Sambar Powder", "MTR", "spices", "sambhar masala", [("100 g", 100, 60, 55)]),
    ("Rasam Powder", "MTR", "spices", "", [("100 g", 100, 55, 50)]),
    ("Cumin Seeds", "Fresho", "spices", "jeera", [("100 g", 100, 65, 56)]),
    ("Mustard Seeds", "Fresho", "spices", "rai sasive", [("100 g", 100, 25, 21)]),
    ("Hing", "LG", "spices", "asafoetida", [("50 g", 50, 95, 90)]),
    ("Fenugreek Seeds", "Fresho", "spices", "methi dana", [("100 g", 100, 25, 21)]),
    ("Black Pepper Whole", "Fresho", "spices", "kali mirch", [("100 g", 100, 110, 95)]),
    ("Tamarind", "Fresho", "spices", "imli hunase", [("200 g", 200, 60, 52)]),
    ("Iodised Salt", "Tata", "spices", "namak salt", [("1 kg", 1000, 28, 28)]),
    ("Rock Salt", "Tata", "spices", "sendha namak", [("1 kg", 1000, 60, 55)]),
    # Nuts & seeds
    ("Roasted Peanuts", "Fresho", "nuts", "groundnut moongphali", [("200 g", 200, 60, 52)]),
    ("Raw Peanuts", "Fresho", "nuts", "groundnut", [("500 g", 500, 110, 95)]),
    ("Almonds", "Happilo", "nuts", "badam", [("200 g", 200, 260, 219)]),
    ("Walnuts", "Happilo", "nuts", "akhrot", [("200 g", 200, 340, 289)]),
    ("Flax Seeds", "True Elements", "nuts", "alsi", [("250 g", 250, 120, 99)]),
    ("Chia Seeds", "True Elements", "nuts", "", [("250 g", 250, 199, 169)]),
    ("Roasted Chana", "Fresho", "nuts", "bengal gram roasted snack", [("500 g", 500, 90, 79)]),
    ("Makhana", "Farmley", "nuts", "fox nut lotus seed snack", [("100 g", 100, 150, 129)]),
    # Sweeteners & traps for a diabetic profile
    ("Sugar", "Madhur", "sweeteners", "white sugar cheeni", [("1 kg", 1000, 60, 55)]),
    ("Organic Jaggery Powder", "24 Mantra Organic", "sweeteners", "gur gud", [("500 g", 500, 95, 85)]),
    ("Honey", "Dabur", "sweeteners", "", [("250 g", 250, 135, 119)]),
    ("Sugar Free Gold", "Sugar Free", "sweeteners", "sucralose sweetener", [("100 pellets", 10, 160, 149)]),
    ("Mixed Fruit Juice", "Real", "beverages", "juice fruit sweetened", [("1 L", 1000, 130, 115)]),
    ("Orange Juice No Added Sugar", "Raw Pressery", "beverages", "juice fruit", [("1 L", 1000, 220, 199)]),
    ("Digestive Biscuits", "McVitie's", "snacks", "biscuit", [("250 g", 250, 70, 63)]),
    ("Sugar Free Digestive Biscuits", "McVitie's", "snacks", "biscuit no added sugar", [("200 g", 200, 85, 78)]),
    ("Green Tea", "Tetley", "beverages", "tea", [("25 bags", 50, 160, 140)]),
    ("Tea Powder", "Red Label", "beverages", "chai tea", [("250 g", 250, 145, 135)]),
    # Ready mixes, sauces
    ("Idli Dosa Batter", "iD Fresh", "ready", "dosa idli batter", [("1 kg", 1000, 90, 85)]),
    ("Ragi Dosa Mix", "MTR", "ready", "finger millet instant", [("500 g", 500, 105, 95)]),
    ("Tomato Ketchup", "Kissan", "ready", "sauce", [("500 g", 500, 125, 115)]),
    # Non-veg
    ("Chicken Breast Boneless", "Licious", "meat", "chicken", [("450 g", 450, 299, 269)]),
    ("Chicken Curry Cut", "Licious", "meat", "chicken", [("500 g", 500, 249, 225)]),
    ("Rohu Fish Curry Cut", "Licious", "meat", "fish", [("500 g", 500, 299, 265)]),
    ("Prawns Medium", "Licious", "meat", "shrimp", [("250 g", 250, 349, 315)]),
]

ADDRESSES = [
    {"id": "addr_home", "addressLine": "12, 4th Cross, Mathikere, Bengaluru 560054 (demo)",
     "phoneNumber": "98XXXXXX01", "addressCategory": "Home", "addressTag": "Home"},
    {"id": "addr_hostel", "addressLine": "MSR Nagar, Bengaluru 560054 (demo)",
     "phoneNumber": "98XXXXXX01", "addressCategory": "Other", "addressTag": "Hostel"},
]


def display_name(brand: str, name: str) -> str:
    """'24 Mantra Organic' + 'Organic Jaggery Powder' -> '24 Mantra Organic Jaggery Powder' (no repeated word)."""
    b, n = brand.split(), name.split()
    if b and n and b[-1].lower() == n[0].lower():
        n = n[1:]
    return " ".join(b + n)


def build() -> dict:
    products = []
    for i, (name, brand, cat, tags, packs) in enumerate(P, start=1):
        pid = f"P{i:04d}"
        variations = []
        for j, (pack, grams, mrp, offer) in enumerate(packs, start=1):
            variations.append({
                "spinId": f"SPIN{i:04d}{j}", "skuId": f"SKU{i:04d}{j}", "quantityDescription": pack,
                "displayName": display_name(brand, name), "brandName": brand,
                "price": {"mrp": mrp, "offerPrice": offer}, "isInStockAndAvailable": True,
                "grams": grams,  # stand-in only (used by the price table); stripped from API responses
            })
        products.append({"productId": pid, "parentProductId": pid, "displayName": display_name(brand, name),
                         "brand": brand, "category": cat, "tags": tags, "inStock": True, "isAvail": True,
                         "variations": variations})
    return {"addresses": ADDRESSES, "products": products}


if __name__ == "__main__":
    out = Path(__file__).with_name("catalogue.json")
    data = build()
    out.write_text(json.dumps(data, indent=1))
    print(f"{len(data['products'])} products, {sum(len(p['variations']) for p in data['products'])} SKUs -> {out}")
