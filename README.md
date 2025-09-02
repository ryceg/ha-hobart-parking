This is a pretty straightforward API that interfaces with ArcGIS, and uses filterdescription and filtervalue URL Search params in order to filter.

example

```url
https://parkmyride.au/api/AzureMapsService/MapData/?mapType=ParkingSpot&filterdescription=Parking%20Type&filtervalue=Accessibility
```

For getting all parking spots with `Accessibility` as the value for the `Parking Type` entry in the `attributes`; You can find the attributes at `features[x].properties.poi.attributs[y]` where `x` and `y` are the values that are automagically resolved by Esri. Something more relevant to people would be

```url
https://parkmyride.au/api/AzureMapsService/MapData/?mapType=ParkingSpot&filterdescription=Available%20Spot&filtervalue=Yes
```

Or ```url
https://parkmyride.au/api/AzureMapsService/MapData/?mapType=ParkingSpot&filterdescription=Stay%20Time&filtervalue=3%20Hours

Worth noting that the `freespots` attribute is always `0` on parking spots; it's only used for carparks. Also, if the filter doesn't work or no values are returned by a search of the API, it returns the whole thing, with no filtering. Why that is, is beyond me.
