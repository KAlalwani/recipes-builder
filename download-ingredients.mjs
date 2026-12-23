// Run with Node 18+:  node download-ingredients.mjs
import { mkdir, writeFile } from "node:fs/promises";

const names = `Chicken thighs, boneless;Basmati rice;Brown lentils;Vermicelli;Canned chickpeas, drained;Canned fava beans;Onion;Tomato;Garlic;Ginger;Vegetable oil;Olive oil;Salt;Rose water;Dried lime (loomi);Cardamom;Black pepper;Milk;Butter;Plain yogurt;Pita bread;Cucumber;Potato;Carrot;Lemon;Lamb shoulder;Chicken breast;Dates;Paprika;Cloves;Nutmeg;Saffron;Chili powder;All-purpose flour;Asafetida;Avocado;Bell pepper;Bulgur;Cayenne pepper;Chickpeas;Chilies;Chives;Cumin;Egg;Feta cheese;Green onions;Ham bone;Kosher salt;Lacinato kale leaves;Lentils;Persian cucumber;Quinoa;Radishes;Rice;Salt and pepper;Savoy cabbage;Sea salt;Spinach;Sugar;Tahini;Tomato paste;Turmeric;Za'atar;Coriander;Parsley;Garam masala;Baharat (Arabic seven spice);Sumac;Curry powder;Dried oregano;Dried thyme;Bay leaves;Dried mint;Onion powder;Fenugreek;Basil;Dill;Rosemary;Thyme;Sweet potato;Zucchini;Eggplant;Cabbage;Lettuce;Cauliflower;Broccoli;Okra;Mushrooms;Green chili;Pumpkin;Corn;Green beans;Spring onions;Celery;Beetroot;Apple;Banana;Grapes;Watermelon;Raisins;Strawberries;Dried apricots;Lime;Orange;Pomegranate;Mango;Whole chicken;Chicken drumsticks;Beef cubes;Lamb chops;Minced lamb;Shrimp;Salmon fillet;Hammour (grouper) fillet;White fish fillet;Canned tuna;Canned sardines;Heavy cream;Labneh;Cream cheese;Halloumi;Ghee;Cheddar cheese;Short-grain rice;Spaghetti;Couscous;Freekeh;Rolled oats;Red lentils;Dried chickpeas;Kidney beans;White beans;Black-eyed peas;Sunflower oil;Coconut oil;Sesame oil;Brown sugar;Baking powder;Baking soda;Yeast;Cornstarch;Honey;Date syrup;Cocoa powder;Almonds;Walnuts;Pistachios;Cashews;Pine nuts;Sesame seeds;Peanuts;Mustard;Mayonnaise;Ketchup;Soy sauce;Vinegar;Pomegranate molasses;Hot sauce;Khubz (Arabic bread);Tortilla wraps;Coconut milk;Chicken stock;Agave nectar;Canned tomatoes;Tomato sauce;Bread slices;Chili flakes;Panko breadcrumbs;Oil for frying;Japanese curry roux (check label for pork or alcohol);Oil;Burger buns;Cheese slices;Pickle slices;Burger sauce;Powdered sugar;Evaporated milk;Mint;Acai;Vanilla;Granola;Cranberries;Figs;Half-and-half;Steel-cut oats;Shallot;Cherry tomatoes;Cheese;Margarine;Tuna;Jalapeño;Capers;Vegetables;Scotch bonnet pepper;Liquid smoke;Peanut oil;Mahogany rice;Salmon;Chicken bouillon cube;Mozzarella;Tarragon;Orange bell pepper;Puff pastry;Spaghetti noodles;Ground beef;Oregano;Ricotta cheese;Cream;Worcestershire sauce;Cinnamon;Chestnut honey;Cooking oats;Chocolate chips;Olives;Chicken;Parmesan cheese;Pimientos;Romaine lettuce leaves;Scallion;Beef broth;Full fat coconut milk;Vidalia onion;Loaf of bread;Berries;Star anise;Carrots`.split(";");

// Your name -> closest name in TheMealDB (check these visually)
const alias = {
  "Chicken thighs, boneless": "Chicken Thighs", "Canned chickpeas, drained": "Chickpeas",
  "Canned fava beans": "Broad Beans", "Dried lime (loomi)": "Dried Lime", "Plain yogurt": "Yogurt",
  "All-purpose flour": "Plain Flour", "Bulgur": "Bulgar Wheat", "Chilies": "Chilli",
  "Green chili": "Green Chilli", "Green onions": "Spring Onions", "Scallion": "Spring Onions",
  "Zucchini": "Courgettes", "Eggplant": "Aubergine", "Shrimp": "Prawns", "Cornstarch": "Corn Flour",
  "Powdered sugar": "Icing Sugar", "Baking soda": "Bicarbonate Of Soda", "Carrots": "Carrot",
  "Khubz (Arabic bread)": "Pita Bread", "Ground beef": "Minced Beef",
};

const norm = (s) => s.toLowerCase().replace(/[^a-z]/g, "").replace(/(es|s)$/, "");
const res = await fetch("https://www.themealdb.com/api/json/v1/1/list.php?i=list");
if (!res.ok) throw new Error(`Ingredient list failed: ${res.status}`);
const known = new Map((await res.json()).meals.map((m) => [norm(m.strIngredient), m.strIngredient]));

await mkdir("ingredients", { recursive: true });
const missing = [];
for (const name of names) {
  const target = alias[name] ?? name;
  const match = known.get(norm(target)) ?? target;
  const img = await fetch(`https://www.themealdb.com/images/ingredients/${encodeURIComponent(match)}.png`);
  if (img.ok && img.headers.get("content-type")?.includes("image")) {
    const file = name.toLowerCase().replace(/[^a-zñ0-9]+/g, "-").replace(/^-|-$/g, "");
    await writeFile(`ingredients/${file}.png`, Buffer.from(await img.arrayBuffer()));
  } else missing.push(name);
  await new Promise((r) => setTimeout(r, 700)); // stay under rate limits
}
await writeFile("missing.txt", missing.join("\n"));
console.log(`Saved ${names.length - missing.length}/${names.length}. Missing: see missing.txt`);
