/**
 * Photos of the landing page. All are openly licensed (found through Openverse) and credited in the footer,
 * as their licenses require. Replace a file and its credit together.
 */
import customer from "@/assets/landing/customer.jpg";
import fabricShop from "@/assets/landing/fabric-shop.jpg";
import florist from "@/assets/landing/florist.jpg";
import market from "@/assets/landing/market.jpg";
import pharmacy from "@/assets/landing/pharmacy.jpg";
import streetFood from "@/assets/landing/street-food.jpg";
import tailor from "@/assets/landing/tailor.jpg";

export const PHOTOS = { customer, fabricShop, florist, market, pharmacy, streetFood, tailor };

/** Sector strip, in the order of `sectors.items` in the landing texts. */
export const SECTOR_PHOTOS = [tailor, streetFood, florist, pharmacy, market];

export const PHOTO_CREDITS = [
  { title: "Fabric shop", author: "Brittany Danisch", license: "CC BY 2.0", url: "https://www.flickr.com/photos/84156343@N00/22373767444" },
  { title: "Fabric shop in Arusha", author: "rboed", license: "CC BY 2.0", url: "https://www.flickr.com/photos/92082510@N04/8368579152" },
  { title: "Street food vendor, Rayong city", author: "tord_remme", license: "CC0 1.0", url: "https://www.flickr.com/photos/136747346@N02/24230280545" },
  { title: "All people smile in the same language", author: "docoverachiever", license: "CC BY 2.0", url: "https://www.flickr.com/photos/90692748@N04/21732718730" },
  { title: "Tanzania", author: "Right to Health", license: "CC BY 2.0", url: "https://www.flickr.com/photos/56518446@N06/5225849825" },
  { title: "Woman in market", author: "Thomas Frost Jensen", license: "CC BY 2.0", url: "https://www.flickr.com/photos/56001653@N06/8079210756" },
  { title: "Texting", author: "nSeika", license: "CC BY 2.0", url: "https://www.flickr.com/photos/33542052@N07/6403048149" },
];
