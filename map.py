# in matplot lib show a map of scotland

import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import os

def plot_scotland_map():
    """
    Plot a map of Scotland with geographic features.
    """
    # Scotland bounds
    scotland_bounds = {
        'min_lon': -9.0,
        'max_lon': 0.5,
        'min_lat': 54.0,
        'max_lat': 61.5
    }
    
    # Calculate center latitude for Mercator projection
    center_lat = (scotland_bounds['min_lat'] + scotland_bounds['max_lat']) / 2
    
    # Create the plot with Mercator projection
    fig = plt.figure(figsize=(7, 9))
    ax = plt.axes(projection=ccrs.Mercator(central_longitude=(scotland_bounds['min_lon'] + scotland_bounds['max_lon']) / 2))
    
    # Set extent to Scotland bounds
    ax.set_extent([scotland_bounds['min_lon'], scotland_bounds['max_lon'],
                   scotland_bounds['min_lat'], scotland_bounds['max_lat']],
                  crs=ccrs.PlateCarree())
    
    # Add map features
    ax.add_feature(cfeature.COASTLINE.with_scale('50m'), linewidth=0.8, edgecolor='gray')
    ax.add_feature(cfeature.BORDERS.with_scale('50m'), linewidth=0.5, edgecolor='gray', linestyle='--')
    ax.add_feature(cfeature.LAND.with_scale('50m'), facecolor='lightgray', alpha=0.5)
    ax.add_feature(cfeature.OCEAN.with_scale('50m'), facecolor='lightblue', alpha=0.5)
    ax.add_feature(cfeature.LAKES.with_scale('50m'), facecolor='lightblue', alpha=0.3)
    
    # Add gridlines
    gl = ax.gridlines(crs=ccrs.PlateCarree(), draw_labels=True,
                     linewidth=0.5, color='gray', alpha=0.5, linestyle='--',
                     xlocs=range(-10, 2, 2), ylocs=range(54, 63, 2))
    gl.top_labels = False
    gl.right_labels = False
    gl.xlabel_style = {'size': 9}
    gl.ylabel_style = {'size': 9}
    
    # Title
    ax.set_title('Map of Scotland', fontsize=14, fontweight='bold', pad=20)
    
    plt.tight_layout()
    
    # Ensure images folder exists
    os.makedirs('images', exist_ok=True)
    # Save the plot
    output_filename = os.path.join('images', 'scotland_map.png')
    plt.savefig(output_filename, dpi=300, bbox_inches='tight')
    print(f"Map saved to: {output_filename}")
    
    # Display the plot
    plt.show()

if __name__ == "__main__":
    plot_scotland_map()
