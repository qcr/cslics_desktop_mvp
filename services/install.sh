#!/bin/bash

# Public licence for commercial/non-commercial use RRA (internationally)
# 
# Each Project IP Owner grants to, or must obtain for, each other Party and any member of the public a perpetual, irrevocable, worldwide, non-exclusive, royalty-free, non-transferable licence (including a right of sub-license to any person (in the case of GBRF including, but not limited to, the Department)) to Use the Project IP and Project Improvements, in the field of reef restoration and adaptation, for:
# 
#   (a) non-commercial purposes, educational and/or research purposes (including for the performance of Core Commonwealth Functions by the Department); and/or
#   (b) commercial purposes, whether in Australia or elsewhere.
# 
# Each Project IP Owner acknowledges that any licence granted to the Department for Core Commonwealth Functions will not be restricted to use in the field of reef restoration and adaptation.
# 
# Derivative works must be distributed with a copy of this licence which does not further restrict the rights of licensees.
# 
# Amendment providing additional Limitation of Liability for QUT
# 
# QUT does not warrant that:
# 
#   (a) software/code is fit for the Approved Purpose, or that it has any particular qualities or characteristics;
#   (b) the software/code is free from errors, viruses, worms, or similar defects;
#   (c) the use of the software/code by the Licensee will lead to any particular result; or
#   (d) the use of the software/code will not infringe the rights (including Intellectual Property rights) of any person.
# 
# Copyright (C) 2025 Queensland University of Technology
# 

# Author: 	Alec Tutin
# Date:		2024-10-16

application_user="cslics"

# Make cslics user (if not already present)
id -u "$application_user" &>/dev/null

if [ $? -ne 0 ]; then
	echo "Creating $application_user user..."
	sudo adduser "$application_user"
fi

# Creating model storage directory
mkdir -p ~/cslics_config/models

# Copy project to /opt/cslics
script_directory=`dirname $0`
project_path=`realpath "$script_directory/.."`
project_name=`basename "$project_path"`

echo "Copying software to installation directory: /opt/cslics/$project_name"
sudo mkdir -p /opt/cslics/
sudo cp -R "$project_path" /opt/cslics/

# Copy service files to systemd directory
echo "Installing services..."

cd "$script_directory"
sudo cp cslics_desktop_mvp.service /lib/systemd/system/

# Enable services
sudo systemctl enable cslics_desktop_mvp.service --now

echo "Done!"
